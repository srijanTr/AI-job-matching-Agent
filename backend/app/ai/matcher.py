"""AI Job Matching Engine.

Real, explainable matching built on:
  * TF-IDF vectorization + cosine similarity (scikit-learn)
  * Optional Sentence-Transformer semantic similarity (graceful fallback
    to TF-IDF when the library is not installed / disabled)
  * Taxonomy-based skill extraction with exact / partial / missing matching
  * Configurable weighted scoring (weights validated to sum to 1.0)

Fairness note: protected attributes (gender, religion, caste, ethnicity,
age...) are never read or used by this engine - only job-relevant signals.
"""
from __future__ import annotations

import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.ai.taxonomy import extract_skills, skill_info
from app.core.config import settings
from app.ai.text_utils import clean_text, tokenize
from app.ai.text_utils import normalize_skill as normalize_skill_name

# Degree levels (higher = more advanced) and how each is written in job posts
# and profiles.  "Bachelor's or Master's" lists alternatives, so the LOWEST
# level mentioned is the actual requirement.
EDUCATION_PATTERNS = [
    (re.compile(r"\bhigh school\b|\b12th\b|\bclass xii\b"), 1),
    (re.compile(r"\bdiploma\b"), 2),
    (re.compile(r"\bbachelor|\bb\.?\s?tech\b|\bb\.?sc\b|\bb\.\s?e\b|\bbca\b|\bundergraduate\b"), 3),
    (re.compile(r"\bmaster|\bm\.?\s?tech\b|\bm\.?sc\b|\bm\.\s?e\b|\bmca\b|\bmba\b|\bpostgraduate\b"), 4),
    (re.compile(r"\bph\.?\s?d\b|\bdoctorate\b"), 5),
]

SEMANTIC_WEIGHT = 0.5  # blend of TF-IDF and (optional) embedding similarity


def _validate_weights(weights: dict[str, float]) -> dict[str, float]:
    """Normalize weights so they sum to exactly 1.0; reject invalid configs."""
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("Matching weights must be positive.")
    return {key: round(value / total, 6) for key, value in weights.items()}


WEIGHTS = _validate_weights(settings.matching_weights)


# ---------------------------------------------------------------------------
# Semantic similarity (TF-IDF baseline + optional sentence transformers)
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _get_embedding_model():
    """Load a SentenceTransformer model if enabled and installed."""
    if not settings.enable_sentence_transformers:
        return None
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        # Graceful degradation: TF-IDF only.  Never fail the request.
        return None


def semantic_similarity(text_a: str, text_b: str) -> float:
    """Cosine similarity between two texts in [0, 1].

    Uses TF-IDF always; blends Sentence-Transformer embeddings when
    available for better semantic (paraphrase) matching.
    """
    docs = [clean_text(text_a) or "empty", clean_text(text_b) or "empty"]
    vectorizer = TfidfVectorizer(tokenizer=tokenize, token_pattern=None)
    matrix = vectorizer.fit_transform(docs)
    tfidf_score = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])

    model = _get_embedding_model()
    if model is not None:
        try:
            embeddings = model.encode(docs)
            from sklearn.metrics.pairwise import cosine_similarity as cos

            emb_score = float(cos([embeddings[0]], [embeddings[1]])[0][0])
            emb_score = max(0.0, min(1.0, (emb_score + 1) / 2))
            return round(SEMANTIC_WEIGHT * tfidf_score + (1 - SEMANTIC_WEIGHT) * emb_score, 4)
        except Exception:
            pass  # fall back to pure TF-IDF score
    return round(tfidf_score, 4)


def similarity_batch(reference: str, candidates: list[str]) -> list[float]:
    """Vectorize `reference` against many `candidates` in one pass (faster)."""
    docs = [clean_text(reference) or "empty"] + [clean_text(c) or "empty" for c in candidates]
    vectorizer = TfidfVectorizer(tokenizer=tokenize, token_pattern=None)
    matrix = vectorizer.fit_transform(docs)
    sims = cosine_similarity(matrix[0:1], matrix[1:]) [0]
    return [round(max(0.0, float(s)), 4) for s in sims]


def job_similarities(resume_text: str, jobs: list[dict]) -> list[float]:
    """Similarity of one resume to each job.

    TF-IDF weights depend on the whole set of jobs, so every score has to be
    computed against the same set to be comparable.
    """
    if not jobs:
        return []
    return similarity_batch(
        resume_text, [f"{j.get('title', '')} {j.get('description', '')}" for j in jobs])


# ---------------------------------------------------------------------------
# Skill matching (exact / partial / missing)
# ---------------------------------------------------------------------------

def canonical_skill(name: str) -> str:
    """The taxonomy's spelling: 'reactjs' -> 'React'.  Unknown skills stay as typed."""
    known = skill_info(name)
    return known["name"] if known else name.strip()


def merge_skills(*lists: list[str]) -> list[str]:
    """Combine skill lists, counting different spellings of a skill once."""
    merged: dict[str, str] = {}
    for name in (canonical_skill(s) for skills in lists for s in skills or []):
        if name:
            merged.setdefault(name.lower(), name)
    return sorted(merged.values(), key=str.lower)


def compare_skills(candidate_skills: list[str], required_skills: list[str]) -> dict:
    """Compare skill lists.  Partial match = one skill name token-overlaps
    another (e.g. 'python' vs 'python scripting') or alias proximity."""
    cand_norm = {normalize_skill_name(canonical_skill(s)) for s in candidate_skills}
    cand_tokens = {tok for s in cand_norm for tok in s.split()}
    matched, partial, missing = [], [], []

    for req in required_skills:
        req_norm = normalize_skill_name(canonical_skill(req))
        if req_norm in cand_norm:
            matched.append(req)
            continue
        req_tokens = [t for t in req_norm.split() if len(t) > 2]
        overlap = any(t in cand_tokens for t in req_tokens)
        if overlap:
            partial.append(req)
        else:
            missing.append(req)
    return {"matched": matched, "partial": partial, "missing": missing}


# ---------------------------------------------------------------------------
# Component scorers
# ---------------------------------------------------------------------------

def _score_skills(skill_cmp: dict, total_required: int) -> float:
    """Technical-skill score: full match = 1.0, partial = 0.5."""
    if total_required == 0:
        return 0.5  # neutral when the job lists no explicit skills
    earned = len(skill_cmp["matched"]) + 0.5 * len(skill_cmp["partial"])
    return round(earned / total_required, 4)


def _education_levels(text: str | None) -> list[int]:
    """Every degree level mentioned in free text such as "B.Tech or M.Tech"."""
    lowered = (text or "").lower()
    return [level for pattern, level in EDUCATION_PATTERNS if pattern.search(lowered)]


def _score_education(candidate_degree: str | None, required_education: str | None) -> tuple[float, str]:
    required_text = (required_education or "").lower()
    if not required_text:
        return 1.0, "No specific education requirement listed."

    accepted_levels = _education_levels(required_text)
    if not accepted_levels:
        return 1.0, f"No specific degree level found in the requirement ({required_education})."
    required_level = min(accepted_levels)

    # Profiles may hold a parsed label ("Bachelor's") or free text ("B.Tech CSE").
    candidate_levels = _education_levels(candidate_degree)
    if not candidate_levels:
        # Unknown is not the same as unqualified: stay neutral and say so.
        return 0.5, "Degree not found in your profile or resume; add it for an accurate score."
    candidate_level = max(candidate_levels)
    if candidate_level >= required_level:
        return 1.0, f"Candidate degree meets or exceeds the requirement ({required_education})."
    if candidate_level == required_level - 1:
        return 0.5, f"Candidate education is one level below the preferred {required_education}."
    return 0.0, f"Candidate education is below the required {required_education}."


def _score_experience(candidate_years: float, min_years: float, max_years: float | None) -> tuple[float, str]:
    if min_years <= 0:
        return 1.0, "Role is open to entry-level candidates."
    if max_years and candidate_years > max_years:
        return 0.8, "Candidate exceeds the expected experience band but is qualified."
    if candidate_years >= min_years:
        return 1.0, f"Candidate experience ({candidate_years:g} yrs) meets the {min_years:g}+ yr requirement."
    gap = min_years - candidate_years
    ratio = max(0.0, 1 - gap / max(min_years, 1))
    return round(ratio * 0.9, 4), (
        f"Candidate has {candidate_years:g} yrs vs {min_years:g}+ yrs required."
    )


def _score_projects(projects: list, matched_skills: list) -> tuple[float, str]:
    project_count = len(projects or [])
    project_text = " ".join(projects or []).lower()
    tech_overlap = sum(1 for s in matched_skills if s.lower() in project_text)
    base = min(project_count / 2, 1.0) * 0.6  # 2+ projects -> full base score
    bonus = min(tech_overlap / 3, 1.0) * 0.4  # project tech overlapping matched skills
    score = round(base + bonus, 4)
    detail = f"{project_count} project(s) found"
    if tech_overlap:
        detail += f", {tech_overlap} use relevant technologies"
    return score, detail + "."


def _score_location(pref_locations: list, pref_mode: str | None,
                    job_location: str, job_mode: str) -> tuple[float, str]:
    score = 0.5
    reasons = []
    job_loc_tokens = {t for t in clean_text(job_location).split() if len(t) > 2}
    if pref_locations:
        pref_tokens = {t for loc in pref_locations for t in clean_text(loc).split() if len(t) > 2}
        if job_loc_tokens & pref_tokens:
            score = max(score, 1.0)
            reasons.append("job location matches a preferred location")
    if pref_mode and pref_mode.lower() == (job_mode or "").lower():
        score = max(score, 1.0)
        reasons.append(f"work mode ({job_mode}) matches preference")
    elif job_mode == "remote":
        score = max(score, 0.8)
        reasons.append("remote role (broadly accessible)")
    if not reasons:
        reasons.append("no explicit location/work-mode preference match found")
    text = "; ".join(reasons)
    return score, f"{text[0].upper()}{text[1:]}."


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def compute_match(
    resume_text: str,
    candidate: dict,
    job: dict,
    skills_sim: float | None = None,
) -> dict:
    """Compute an explainable 0-100 compatibility score for candidate vs job.

    ``candidate`` keys used: degree, technical_skills, soft_skills, projects,
    years_of_experience, preferred_locations, work_mode_preference.
    ``job`` keys used: title, description, required_skills, required_education,
    min_experience_years, max_experience_years, location, work_mode.
    """
    required_skills = job.get("required_skills") or []
    candidate_skills = (candidate.get("technical_skills") or []) + (candidate.get("soft_skills") or [])
    skill_cmp = compare_skills(candidate_skills, required_skills)

    skill_score = _score_skills(skill_cmp, len(required_skills))
    edu_score, edu_reason = _score_education(
        candidate.get("degree"), job.get("required_education")
    )
    exp_score, exp_reason = _score_experience(
        float(candidate.get("years_of_experience") or 0.0),
        float(job.get("min_experience_years") or 0.0),
        job.get("max_experience_years"),
    )
    proj_score, proj_reason = _score_projects(
        candidate.get("projects"), skill_cmp["matched"]
    )

    role_text = f"{job.get('title', '')} {job.get('description', '')}"
    if skills_sim is None:
        skills_sim = semantic_similarity(resume_text, role_text)
    # Scale raw TF-IDF similarity (typically 0.05-0.6) into a usable range.
    role_score = round(min(1.0, skills_sim * 2.2), 4)

    loc_score, loc_reason = _score_location(
        candidate.get("preferred_locations") or [],
        candidate.get("work_mode_preference"),
        job.get("location", ""),
        job.get("work_mode", "onsite"),
    )

    components = {
        "technical_skills": {"score": skill_score, "weight": WEIGHTS["technical_skills"]},
        "education": {"score": edu_score, "weight": WEIGHTS["education"], "reason": edu_reason},
        "experience": {"score": exp_score, "weight": WEIGHTS["experience"], "reason": exp_reason},
        "projects": {"score": proj_score, "weight": WEIGHTS["projects"], "reason": proj_reason},
        "role_relevance": {"score": role_score, "weight": WEIGHTS["role_relevance"],
                           "semantic_similarity": skills_sim},
        "location_preferences": {"score": loc_score, "weight": WEIGHTS["location_preferences"],
                                 "reason": loc_reason},
    }

    overall = sum(c["score"] * c["weight"] for c in components.values()) * 100
    overall = round(min(100.0, max(0.0, overall)), 1)

    return {
        "overall_score": overall,
        "component_scores": components,
        "matched_skills": skill_cmp["matched"],
        "partial_skills": skill_cmp["partial"],
        "missing_skills": skill_cmp["missing"],
        "explanation": _build_explanation(overall, skill_cmp, components),
        "recommendations": _build_recommendations(skill_cmp, components),
        "weights": WEIGHTS,
        "disclaimer": (
            "Compatibility scores are algorithmic estimates based on resume and "
            "job-description analysis. They are not guaranteed hiring probabilities."
        ),
    }


def _build_explanation(overall: float, skill_cmp: dict, components: dict) -> str:
    matched = ", ".join(skill_cmp["matched"][:8]) or "none"
    missing = ", ".join(skill_cmp["missing"][:8]) or "none"
    parts = ", ".join(
        f"{name.replace('_', ' ')} {c['score']:.0%} x {c['weight']:.0%}" for name, c in components.items()
    )
    return (
        f"Overall compatibility: {overall}/100. "
        f"Matched {len(skill_cmp['matched'])} required skill(s) [{matched}]. "
        f"Missing {len(skill_cmp['missing'])} skill(s) [{missing}]. "
        f"Weighted components (score x weight): {parts}."
    )


def _build_recommendations(skill_cmp: dict, components: dict) -> list[str]:
    recs: list[str] = []
    if skill_cmp["missing"]:
        recs.append(f"Learn or highlight experience with: {', '.join(skill_cmp['missing'][:5])}.")
    if skill_cmp["partial"]:
        recs.append(
            f"Clarify partial skills on your resume: {', '.join(skill_cmp['partial'][:5])}."
        )
    if components["education"]["score"] < 1.0:
        recs.append(components["education"]["reason"])
    if components["experience"]["score"] < 1.0:
        recs.append("Emphasize internships/projects that demonstrate relevant experience.")
    if components["projects"]["score"] < 0.6:
        recs.append("Add 1-2 projects that use the technologies this role requires.")
    if not recs:
        recs.append("Strong overall alignment - tailor your resume keywords to this job description.")
    return recs