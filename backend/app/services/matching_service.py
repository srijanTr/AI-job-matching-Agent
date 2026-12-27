"""Matching service: assembles candidate context and persists match results."""
from __future__ import annotations

from sqlalchemy.orm import Session, joinedload

from app.agents.orchestrator import get_orchestrator
from app.models.job import Job, JobMatch
from app.models.resume import Resume
from app.models.user import User, UserProfile
from app.services.job_service import job_to_dict


def build_candidate_dict(db: Session, user: User) -> dict:
    """Merge profile + latest analyzed resume into engine input.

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
    }
    if profile:
        candidate.update({
            "degree": profile.degree or profile.education,
            "technical_skills": list(profile.technical_skills or []),
            "soft_skills": list(profile.soft_skills or []),
            "projects": [
                p if isinstance(p, str) else p.get("name", "")
                for p in (profile.projects or [])
            ],
            "years_of_experience": float(profile.work_experience_years or 0),
            "preferred_locations": list(profile.preferred_locations or []),
            "work_mode_preference": profile.work_mode_preference,
        })

    latest_resume = (
        db.query(Resume)
        .filter(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    if latest_resume and latest_resume.parsed_text:
        from app.ai.resume_parser import parse_resume

        extracted = parse_resume(latest_resume.parsed_text)
        if extracted.get("degree"):
            candidate["degree"] = extracted["degree"]
        if extracted.get("technical_skills"):
            candidate["technical_skills"] = sorted(
                set(candidate["technical_skills"]) | set(extracted["technical_skills"])
            )
        if extracted.get("soft_skills"):
            candidate["soft_skills"] = sorted(
                set(candidate["soft_skills"]) | set(extracted["soft_skills"])
            )
        if extracted.get("projects"):
            candidate["projects"] = candidate["projects"] + extracted["projects"]
        if extracted.get("years_of_experience"):
            candidate["years_of_experience"] = max(
                candidate["years_of_experience"], extracted["years_of_experience"]
            )
    return candidate


def get_resume_text(db: Session, user_id: int, resume_id: int | None = None) -> str:
    """Return parsed text of the requested (or latest) resume."""
    query = db.query(Resume).filter(Resume.user_id == user_id)
    if resume_id:
        query = query.filter(Resume.id == resume_id)
    resume = query.order_by(Resume.created_at.desc()).first()
    return (resume.parsed_text or "") if resume else ""


def run_match(db: Session, user: User, job: Job, resume_id: int | None = None) -> dict:
    """Match user against a single job and persist the JobMatch row."""
    resume_text = get_resume_text(db, user.id, resume_id)
    candidate = build_candidate_dict(db, user)
    result = get_orchestrator().match_job(resume_text, candidate, job_to_dict(job))

    match_row = JobMatch(
        user_id=user.id,
        job_id=job.id,
        resume_id=resume_id,
        overall_score=result["overall_score"],
        component_scores=result["component_scores"],
        matched_skills=result["matched_skills"],
        partial_skills=result["partial_skills"],
        missing_skills=result["missing_skills"],
        explanation=result["explanation"],
        recommendations=result["recommendations"],
    )
    db.add(match_row)
    db.commit()
    result["match_id"] = match_row.id
    return result


def rank_all_jobs(db: Session, user: User, resume_id: int | None = None,
                  top_n: int = 20, persist: bool = True) -> list[dict]:
    """Rank every active job against the candidate and persist results."""
    resume_text = get_resume_text(db, user.id, resume_id)
    candidate = build_candidate_dict(db, user)
    jobs = (
        db.query(Job)
        .options(joinedload(Job.company), joinedload(Job.skills))
        .filter(Job.status == "active")
        .all()
    )
    job_dicts = [job_to_dict(j) for j in jobs]
    results = get_orchestrator().rank_jobs(resume_text, candidate, job_dicts, top_n)

    if persist and results:
        job_lookup = {j.id: j for j in jobs}
        for r in results:
            job = job_lookup.get(r.get("job_id"))
            if not job:
                continue
            db.add(JobMatch(
                user_id=user.id,
                job_id=job.id,
                resume_id=resume_id,
                overall_score=r["overall_score"],
                component_scores=r["component_scores"],
                matched_skills=r["matched_skills"],
                partial_skills=r["partial_skills"],
                missing_skills=r["missing_skills"],
                explanation=r["explanation"],
                recommendations=r["recommendations"],
            ))
        db.commit()
    return results