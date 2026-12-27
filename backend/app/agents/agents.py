"""The six logical AI agents.

Each agent performs real backend operations (parsing, scoring, ranking,
evaluation) on structured inputs and returns structured results.  They are
coordinated by :mod:`app.agents.orchestrator`.
"""
from __future__ import annotations

from app.ai import llm
from app.ai.interview_bank import pick_questions
from app.ai.matcher import compute_match, semantic_similarity, similarity_batch
from app.ai.resume_parser import parse_resume
from app.ai.text_utils import tokenize


class ResumeAnalysisAgent:
    """Extracts and analyzes candidate information from resume text."""

    name = "resume_analysis"

    def analyze(self, resume_text: str) -> dict:
        extracted = parse_resume(resume_text)
        report = self._quality_report(extracted)
        return {"extracted": extracted, "report": report}

    def _quality_report(self, data: dict) -> dict:
        """Evidence-based resume quality scoring (0-100)."""
        checks: list[dict] = []

        def check(label: str, ok: bool, weight: int, tip: str):
            checks.append({"item": label, "passed": bool(ok), "weight": weight, "tip": tip})

        check("Contact email present", data.get("email"), 10,
              "Add a professional email address.")
        check("Phone number present", data.get("phone"), 5,
              "Add a contact phone number.")
        check("Name detected", data.get("name"), 10,
              "Put your full name as the first line of the resume.")
        check("Education section", "education" in data.get("sections_found", []), 15,
              "Add an Education section with degree, college and year.")
        check("Skills listed", len(data.get("technical_skills", [])) >= 3, 15,
              "List at least 3-5 technical skills.")
        check("Projects included", len(data.get("projects", [])) >= 1, 10,
              "Add 1-2 projects with the technologies used.")
        check("Experience or internships",
              bool(data.get("experience") or data.get("internships")), 15,
              "Add internship or work experience details.")
        check("Reasonable length", 200 <= data.get("word_count", 0) <= 1200, 10,
              "Keep the resume between 1-2 pages (300-900 words).")
        check("Certifications", len(data.get("certifications", [])) >= 1, 5,
              "Add relevant certifications if you have them.")
        check("Achievements", len(data.get("achievements", [])) >= 1, 5,
              "Highlight awards, ranks or measurable achievements.")

        score = sum(c["weight"] for c in checks if c["passed"])
        missing = [c["tip"] for c in checks if not c["passed"]]
        return {
            "quality_score": score,
            "completeness_percent": score,
            "checks": checks,
            "missing_information": missing,
            "skill_count": {
                "technical": len(data.get("technical_skills", [])),
                "soft": len(data.get("soft_skills", [])),
            },
            "sections_found": data.get("sections_found", []),
        }


class JobMatchingAgent:
    """Compares a candidate profile with a single job, with explanation."""

    name = "job_matching"

    def match(self, resume_text: str, candidate: dict, job: dict) -> dict:
        return compute_match(resume_text, candidate, job)


class JobRecommendationAgent:
    """Ranks many jobs against a candidate in one efficient pass."""

    name = "job_recommendation"

    def rank(self, resume_text: str, candidate: dict, jobs: list[dict],
             top_n: int = 20) -> list[dict]:
        """Compute per-job matches, batch the semantic similarity, rank desc."""
        if not jobs:
            return []
        job_texts = [f"{j.get('title', '')} {j.get('description', '')}" for j in jobs]
        sims = similarity_batch(resume_text, job_texts)
        results = [
            compute_match(resume_text, candidate, job, skills_sim=sim)
            for job, sim in zip(jobs, sims)
        ]
        for job, result in zip(jobs, results):
            result["job_id"] = job.get("id")
            result["job_title"] = job.get("title")
            result["company_name"] = job.get("company_name")
        results.sort(key=lambda r: r["overall_score"], reverse=True)
        return results[:top_n]


class CareerGuidanceAgent:
    """Suggests career paths and skill improvements from real profile data."""

    name = "career_guidance"

    SYSTEM_PROMPT = (
        "You are an expert career coach. Use ONLY the candidate data provided. "
        "Never invent experience, skills or facts. Be concrete and encouraging."
    )

    def guide(self, candidate: dict, question: str = "") -> dict:
        skills = candidate.get("technical_skills", [])
        roles = candidate.get("preferred_roles", [])
        fallback = self._fallback(candidate)
        if not llm.is_enabled():
            return fallback
        prompt = (
            f"Candidate profile: skills={skills}, preferred_roles={roles}, "
            f"degree={candidate.get('degree')}, "
            f"experience_years={candidate.get('years_of_experience', 0)}.\n"
            f"Question: {question or 'Suggest a career path and skill plan.'}"
        )
        result = llm.generate(self.SYSTEM_PROMPT, prompt, fallback["text"])
        return {"text": result["text"], "mode": result["mode"]}

    def _fallback(self, candidate: dict) -> dict:
        skills = candidate.get("technical_skills", [])
        roles = candidate.get("preferred_roles", [])
        lines = ["Based on your actual profile data:"]
        if skills:
            lines.append(f"- Your strongest current skills: {', '.join(skills[:8])}.")
        if roles:
            lines.append(f"- Roles matching your stated preference: {', '.join(roles)}.")
        else:
            lines.append("- Set preferred job roles in your profile for sharper guidance.")
        lines.append("- Run Skill Gap Analysis on a target role to see exactly which skills to learn next.")
        lines.append("- (Demo mode: configure LLM_API_KEY in .env for full generative guidance.)")
        return {"text": "\n".join(lines), "mode": "demo"}


class ResumeOptimizationAgent:
    """Produces job-specific resume improvement suggestions."""

    name = "resume_optimization"

    SYSTEM_PROMPT = (
        "You are a professional resume writer and ATS expert. Improve the given "
        "bullet/summary using ONLY facts provided. Never add fake experience, "
        "skills or achievements."
    )

    def suggest(self, resume_text: str, job: dict | None = None,
                bullet: str = "") -> dict:
        missing, tips = [], []
        if job:
            required = job.get("required_skills") or []
            found = {s.lower() for s in tokenize(resume_text)}
            missing = [
                s for s in required
                if not any(t in found for t in s.lower().split() if len(t) > 2)
            ]
            if missing:
                tips.append(
                    "Work these job keywords into relevant bullets where truthful: "
                    f"{', '.join(missing[:6])}."
                )
        if not tips:
            tips.append("Quantify achievements (numbers, percentages, scale) in every bullet.")
            tips.append("Start bullets with strong action verbs (built, designed, reduced, automated).")
        fallback = {"suggestions": tips, "missing_keywords": missing, "mode": "demo"}
        if not llm.is_enabled():
            return fallback
        prompt = (
            f"Resume excerpt:\n{resume_text[:3000]}\n\n"
            f"Job required skills: {(job or {}).get('required_skills', [])}\n"
            f"Improve this bullet: {bullet or '(not provided - give general advice)'}"
        )
        result = llm.generate(self.SYSTEM_PROMPT, prompt,
                              " ".join(fallback["suggestions"]))
        return {"suggestions": [result["text"]], "missing_keywords": missing,
                "mode": result["mode"]}


class InterviewPreparationAgent:
    """Generates questions and evaluates answers with real heuristics (+LLM)."""

    name = "interview_preparation"

    SYSTEM_PROMPT = (
        "You are an interview coach. Evaluate the candidate's answer for "
        "relevance and completeness compared to a reference answer. Return JSON "
        "with keys: score (0-100), feedback (string), weak_topics (list)."
    )

    def questions(self, role: str, category: str = "mixed", count: int = 5) -> dict:
        selected = pick_questions(role=role, category=category, count=count)
        return {"questions": selected, "source": "curated_bank"}

    def evaluate(self, question: dict, user_answer: str) -> dict:
        if not user_answer or not user_answer.strip():
            return {"score": 0, "feedback": "No answer provided.",
                    "weak_topics": [question.get("category", "general")],
                    "mode": "heuristic"}
        reference = question.get("sample_answer", "")
        relevance = semantic_similarity(user_answer, reference)
        ref_tokens = set(tokenize(reference))
        ans_tokens = set(tokenize(user_answer))
        coverage = len(ref_tokens & ans_tokens) / max(len(ref_tokens), 1)
        length_factor = min(len(user_answer.split()) / 40, 1.0)
        score = round(100 * min(1.0, 0.5 * relevance * 2.2 + 0.3 * coverage
                                + 0.2 * length_factor), 1)
        weak = [] if score >= 70 else [question.get("category", "general")]
        feedback = (
            f"Relevance {relevance:.2f}, key-concept coverage {coverage:.0%}, "
            f"detail level {length_factor:.0%}. "
            + ("Strong answer." if score >= 70
               else "Expand with specifics, examples and key terminology.")
        )
        return {"score": score, "feedback": feedback, "weak_topics": weak,
                "mode": "heuristic"}