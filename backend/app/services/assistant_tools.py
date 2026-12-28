"""Read-only tools the career assistant can call.

The signed-in user is fixed when the toolbox is created.  The LLM never
supplies a user id, so it cannot read another user's data.  Contact details
(email, phone) are not returned by any tool.
"""
from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session, joinedload

from app.agents.assistant import tool_spec, validation_message
from app.agents.orchestrator import get_orchestrator
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.services import job_service, matching_service

logger = logging.getLogger(__name__)


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(_Args):
    pass


class SearchJobsArgs(_Args):
    query: str = Field(default="", max_length=100,
                       description="One word from the job title or description. Leave empty "
                                   "to list every job that fits the other filters.")
    skill: str = Field(default="", max_length=100, description="One required skill, e.g. Python.")
    location: str = Field(default="", max_length=100, description="City or country.")
    work_mode: Literal["any", "remote", "hybrid", "onsite"] = "any"
    limit: int = Field(default=5, ge=1, le=10)


class RankJobsArgs(_Args):
    top_n: int = Field(default=5, ge=1, le=10, description="How many top jobs to return.")


class ExplainMatchArgs(_Args):
    job_id: int = Field(description="job_id returned by search_jobs or rank_jobs.")


class AssistantToolbox:
    """Tools bound to one user and one database session."""

    def __init__(self, db: Session, user: User) -> None:
        self._db = db
        self._user = user
        self.seen_jobs: dict[int, dict] = {}
        self._tools = {
            "get_profile": (
                "Get the user's skills, degree, experience, preferences and resume quality score.",
                NoArgs, self._get_profile),
            "search_jobs": (
                "Search active jobs by keyword, skill, location or work mode.",
                SearchJobsArgs, self._search_jobs),
            "rank_jobs": (
                "Score all active jobs against the user and return the best matches.",
                RankJobsArgs, self._rank_jobs),
            "explain_match": (
                "Explain the user's score for one job: each factor, matched and missing skills.",
                ExplainMatchArgs, self._explain_match),
        }

    def specs(self) -> list[dict]:
        return [tool_spec(name, text, args) for name, (text, args, _) in self._tools.items()]

    def run(self, name: str, arguments: dict) -> dict:
        """Run one tool.  Failures come back as ``{"error": ...}`` for the model."""
        if name not in self._tools:
            return {"error": f"Unknown tool '{name}'. Available: {', '.join(self._tools)}."}
        _, args_model, handler = self._tools[name]
        try:
            args = args_model.model_validate(arguments)
        except ValidationError as exc:
            return {"error": validation_message(exc)}
        try:
            return handler(args)
        except Exception:
            logger.exception("Assistant tool %s crashed", name)
            return {"error": "The tool failed. Try another tool or tell the user."}

    # -- Tools ---------------------------------------------------------------

    def _get_profile(self, _: NoArgs) -> dict:
        candidate = matching_service.build_candidate_dict(self._db, self._user)
        resume = (
            self._db.query(Resume)
            .filter(Resume.user_id == self._user.id)
            .order_by(Resume.created_at.desc())
            .first()
        )
        profile = self._user.profile
        return {
            "technical_skills": candidate["technical_skills"],
            "soft_skills": candidate["soft_skills"],
            "degree": candidate["degree"],
            "years_of_experience": candidate["years_of_experience"],
            "preferred_roles": list((profile.preferred_roles if profile else None) or []),
            "preferred_locations": candidate["preferred_locations"],
            "work_mode_preference": candidate["work_mode_preference"],
            "resume_uploaded": resume is not None,
            "resume_quality_score": resume.quality_score if resume else None,
        }

    def _search_jobs(self, args: SearchJobsArgs) -> dict:
        jobs, total = job_service.search_jobs(
            self._db, q=args.query, skill=args.skill, location=args.location,
            work_mode="" if args.work_mode == "any" else args.work_mode, limit=args.limit,
        )
        for job in jobs:
            self._remember(job.id, job.title, job.company.name if job.company else "")
        hint = {} if total else {"hint": "No jobs found. Retry with fewer filters or no query."}
        return {
            **hint,
            "total": total,
            "jobs": [
                {
                    "job_id": job.id,
                    "title": job.title,
                    "company": job.company.name if job.company else "",
                    "location": job.location,
                    "work_mode": job.work_mode,
                    "min_experience_years": job.min_experience_years,
                    "required_skills": [s.skill for s in job.skills],
                    "is_sample_listing": job.source == "sample",
                }
                for job in jobs
            ],
        }

    def _rank_jobs(self, args: RankJobsArgs) -> dict:
        results = matching_service.rank_all_jobs(
            self._db, self._user, top_n=args.top_n, persist=False
        )
        for r in results:
            self._remember(r["job_id"], r["job_title"], r["company_name"])
        return {
            "jobs": [
                {
                    "job_id": r["job_id"],
                    "title": r["job_title"],
                    "company": r["company_name"],
                    "score_out_of_100": r["overall_score"],
                    "matched_skills": r["matched_skills"],
                    "missing_skills": r["missing_skills"],
                }
                for r in results
            ]
        }

    def _explain_match(self, args: ExplainMatchArgs) -> dict:
        job = (
            self._db.query(Job)
            .options(joinedload(Job.company), joinedload(Job.skills))
            .filter(Job.id == args.job_id, Job.status == "active")
            .first()
        )
        if not job:
            return {"error": f"No active job with job_id {args.job_id}."}
        resume_text = matching_service.get_resume_text(self._db, self._user.id)
        result = get_orchestrator().match_job(
            resume_text,
            matching_service.build_candidate_dict(self._db, self._user),
            job_service.job_to_dict(job),
        )
        self._remember(job.id, job.title, job.company.name if job.company else "")
        # The engine gives no reason for these two; without one the LLM makes one up.
        reasons = {
            "technical_skills": (
                f"{len(result['matched_skills'])} matched and {len(result['partial_skills'])} "
                f"partly matched of {len(job.skills)} required skills."
            ),
            "role_relevance": (
                "Word similarity between the resume and the job description." if resume_text
                else "No resume uploaded, so there is no text to compare with the job."
            ),
        }
        return {
            "job_id": job.id,
            "title": job.title,
            "score_out_of_100": result["overall_score"],
            "factors": {
                name: {
                    "points": round(c["score"] * c["weight"] * 100, 1),
                    "max_points": round(c["weight"] * 100, 1),
                    "reason": c.get("reason") or reasons.get(name),
                }
                for name, c in result["component_scores"].items()
            },
            "matched_skills": result["matched_skills"],
            "partial_skills": result["partial_skills"],
            "missing_skills": result["missing_skills"],
            "recommendations": result["recommendations"],
        }

    def _remember(self, job_id: int, title: str, company: str) -> None:
        self.seen_jobs[job_id] = {"job_id": job_id, "title": title, "company": company}
