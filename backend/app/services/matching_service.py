"""Matching service: assembles candidate context and persists match results."""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session, joinedload

from app.agents.orchestrator import get_orchestrator
from app.ai.matcher import job_similarities, merge_skills
from app.models.job import Job, JobMatch
from app.models.resume import Resume
from app.models.user import User, UserProfile
from app.services.job_service import job_to_dict


def find_resume(db: Session, user_id: int, resume_id: int | None = None) -> Resume | None:
    """The user's requested resume, or the latest one."""
    query = db.query(Resume).filter(Resume.user_id == user_id)
    if resume_id is not None:
        query = query.filter(Resume.id == resume_id)
    return query.order_by(Resume.id.desc()).first()


def build_candidate_dict(db: Session, user: User, resume_id: int | None = None) -> dict:
    """Merge profile + the requested (or latest) resume into engine input.

    Resume-extracted data overrides stale profile fields; profile fills
    gaps.  Only real stored data is used - nothing is invented.
    """
    profile: UserProfile | None = user.profile
    candidate = {
        "degree": None,
        "technical_skills": [],
        "soft_skills": [],
        "projects": [],
        "years_of_experience": 0.0,
        "preferred_locations": [],
        "work_mode_preference": None,
        "preferred_roles": [],
    }
    if profile:
        candidate.update({
            "degree": profile.degree or profile.education,
            "technical_skills": merge_skills(profile.technical_skills),
            "soft_skills": merge_skills(profile.soft_skills),
            "projects": [
                p if isinstance(p, str) else p.get("name", "")
                for p in (profile.projects or [])
            ],
            "years_of_experience": float(profile.work_experience_years or 0),
            "preferred_locations": list(profile.preferred_locations or []),
            "work_mode_preference": profile.work_mode_preference,
            "preferred_roles": list(profile.preferred_roles or []),
        })

    resume = find_resume(db, user.id, resume_id)
    if resume and resume.parsed_text:
        from app.ai.resume_parser import parse_resume

        extracted = parse_resume(resume.parsed_text)
        if extracted.get("degree"):
            candidate["degree"] = extracted["degree"]
        if extracted.get("technical_skills"):
            candidate["technical_skills"] = merge_skills(
                candidate["technical_skills"], extracted["technical_skills"])
        if extracted.get("soft_skills"):
            candidate["soft_skills"] = merge_skills(
                candidate["soft_skills"], extracted["soft_skills"])
        if extracted.get("projects"):
            candidate["projects"] = candidate["projects"] + extracted["projects"]
        if extracted.get("years_of_experience"):
            candidate["years_of_experience"] = max(
                candidate["years_of_experience"], extracted["years_of_experience"]
            )
    return candidate


def get_resume_text(db: Session, user_id: int, resume_id: int | None = None) -> str:
    """Return parsed text of the requested (or latest) resume."""
    resume = find_resume(db, user_id, resume_id)
    return (resume.parsed_text or "") if resume else ""


def _save_match(db: Session, user_id: int, resume_id: int | None, result: dict,
                job_id: int) -> int:
    """Store the latest result as the only row for this user/job; return its id.

    One INSERT .. ON CONFLICT statement, so two requests running at the same
    time cannot both insert a row.
    """
    values = {
        "resume_id": resume_id,
        "created_at": func.now(),
        **{field: result[field] for field in (
            "overall_score", "component_scores", "matched_skills", "partial_skills",
            "missing_skills", "explanation", "recommendations",
        )},
    }
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    return db.scalar(
        dialect.insert(JobMatch)
        .values(user_id=user_id, job_id=job_id, **values)
        .on_conflict_do_update(index_elements=["user_id", "job_id"], set_=values)
        .returning(JobMatch.id)
    )


def _active_jobs(db: Session) -> list[dict]:
    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.skills))
        .filter(Job.status == "active")
        .order_by(Job.id)
        .all()
    )
    return [job_to_dict(j) for j in jobs]


def score_job(db: Session, user: User, job: Job, resume_id: int | None = None) -> dict:
    """Score one active job exactly as the ranked list scores it."""
    resume_text = get_resume_text(db, user.id, resume_id)
    jobs = _active_jobs(db)
    position = next(i for i, j in enumerate(jobs) if j["id"] == job.id)
    return get_orchestrator().match_job(
        resume_text, build_candidate_dict(db, user, resume_id), jobs[position],
        job_similarities(resume_text, jobs)[position],
    )


def run_match(db: Session, user: User, job: Job, resume_id: int | None = None) -> dict:
    """Match user against a single active job and persist the JobMatch row."""
    result = score_job(db, user, job, resume_id)
    result["match_id"] = _save_match(db, user.id, resume_id, result, job.id)
    db.commit()
    return result


def has_match_data(db: Session, user: User, resume_id: int | None = None) -> bool:
    """Is there anything to match on?  Without it a score says nothing about the candidate."""
    if get_resume_text(db, user.id, resume_id):
        return True
    candidate = build_candidate_dict(db, user, resume_id)
    return any(candidate[key] for key in (
        "technical_skills", "soft_skills", "degree", "projects", "years_of_experience"))


def rank_all_jobs(db: Session, user: User, resume_id: int | None = None,
                  top_n: int = 20, persist: bool = True) -> list[dict]:
    """Rank every active job against the candidate and persist all results.

    Returns nothing for an empty profile.
    """
    if not has_match_data(db, user, resume_id):
        if persist:  # drop scores left over from deleted data
            db.query(JobMatch).filter(JobMatch.user_id == user.id).delete()
            db.commit()
        return []
    resume_text = get_resume_text(db, user.id, resume_id)
    candidate = build_candidate_dict(db, user, resume_id)
    jobs = _active_jobs(db)
    results = get_orchestrator().rank_jobs(resume_text, candidate, jobs, len(jobs))

    if persist and results:
        # Same order in every request, so parallel ones cannot deadlock.
        for r in sorted(results, key=lambda r: r["job_id"]):
            _save_match(db, user.id, resume_id, r, r["job_id"])
        db.commit()
    return results[:top_n]
