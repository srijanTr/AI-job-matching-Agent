"""Matching engine unit tests - pure algorithm, no HTTP."""
from __future__ import annotations

import pytest

from app.ai.matcher import (
    WEIGHTS, _score_education, compare_skills, compute_match, semantic_similarity, similarity_batch,
)

CANDIDATE = {
    "degree": "Bachelor's",
    "technical_skills": ["Python", "SQL", "REST API", "Git", "Docker"],
    "soft_skills": ["Communication"],
    "projects": ["Built a REST API with FastAPI and PostgreSQL", "Resume parser using Python"],
    "years_of_experience": 1.0,
    "preferred_locations": ["Bengaluru"],
    "work_mode_preference": "hybrid",
}

STRONG_JOB = {
    "title": "Python Backend Developer",
    "description": "Build REST APIs with Python, SQL and Docker. PostgreSQL experience.",
    "required_skills": ["Python", "SQL", "REST API", "Docker", "Git"],
    "required_education": "Bachelor's degree",
    "min_experience_years": 0,
    "location": "Bengaluru, India",
    "work_mode": "hybrid",
}

WEAK_JOB = {
    "title": "Senior Kubernetes Architect",
    "description": "Design Kubernetes clusters, service meshes and cloud infrastructure.",
    "required_skills": ["Kubernetes", "System Design", "Cybersecurity", "AWS"],
    "required_education": "Master's preferred",
    "min_experience_years": 8,
    "location": "New York",
    "work_mode": "onsite",
}


def test_weights_sum_to_one():
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-6
    assert WEIGHTS["technical_skills"] == 0.40


def test_semantic_similarity_ordering():
    similar = semantic_similarity(
        "Python developer building REST APIs with SQL databases",
        "Python backend role with REST API and SQL requirements",
    )
    different = semantic_similarity(
        "Python developer building REST APIs with SQL databases",
        "Kubernetes cluster architect for cloud infrastructure mesh networks",
    )
    assert similar > different


def test_similarity_batch_preserves_ordering():
    # NOTE: batch and pairwise calls fit TF-IDF on different corpora, so
    # absolute values may differ slightly; ordering must be preserved.
    reference = "Python REST API development"
    candidates = ["Python backend with REST APIs", "Kubernetes architecture"]
    batch = similarity_batch(reference, candidates)
    assert all(0.0 <= s <= 1.0 for s in batch)
    assert batch[0] > batch[1]
    pairwise = semantic_similarity(reference, candidates[0])
    assert abs(batch[0] - pairwise) < 0.15  # same order of magnitude


def test_compare_skills_categories():
    result = compare_skills(
        ["Python", "Python Scripting", "SQL"],
        ["Python", "Kubernetes", "SQL"],
    )
    assert "Python" in result["matched"]
    assert "SQL" in result["matched"]
    assert "Kubernetes" in result["missing"]


def test_strong_match_outranks_weak_match():
    strong = compute_match("Python REST API SQL Docker", CANDIDATE, STRONG_JOB)
    weak = compute_match("Python REST API SQL Docker", CANDIDATE, WEAK_JOB)
    assert strong["overall_score"] > weak["overall_score"]
    assert 0 <= strong["overall_score"] <= 100
    assert 0 <= weak["overall_score"] <= 100


def test_perfect_skill_match_scores_high():
    candidate = dict(CANDIDATE)
    candidate["technical_skills"] = ["Python", "SQL", "REST API", "Docker", "Git"]
    result = compute_match("Python SQL REST API Docker Git", candidate, STRONG_JOB)
    assert result["component_scores"]["technical_skills"]["score"] == 1.0
    assert result["overall_score"] >= 80


def test_empty_required_skills_is_neutral():
    job = dict(STRONG_JOB)
    job["required_skills"] = []
    result = compute_match("anything", CANDIDATE, job)
    assert result["component_scores"]["technical_skills"]["score"] == 0.5


def test_explanation_and_recommendations_present():
    result = compute_match("Python SQL", CANDIDATE, WEAK_JOB)
    assert result["explanation"]
    assert result["recommendations"]
    assert "not guaranteed" in result["disclaimer"]


@pytest.mark.parametrize("degree, required, expected", [
    ("Bachelor's", "Bachelor's or Master's degree", 1.0),  # alternatives: lowest is enough
    ("B.Tech CSE", "Bachelor's degree", 1.0),              # free-text degree is understood
    ("Bachelor's", "Master's preferred", 0.5),
    ("High School", "Bachelor's in any discipline", 0.0),  # "any" is not "no requirement"
    ("High School", "Any graduate stream", 1.0),
    (None, "Bachelor's degree", 0.5),                      # unknown is neutral, not a fail
])
def test_education_score(degree, required, expected):
    assert _score_education(degree, required)[0] == expected


def test_ranking_quality_does_not_regress():
    from evaluation.ranking_eval import evaluate, rank_with_engine

    result = evaluate(rank_with_engine)
    assert result["cases"] == 16
    assert result["hit_at_1"] >= 0.9
    assert result["recall_at_3"] >= 0.9
