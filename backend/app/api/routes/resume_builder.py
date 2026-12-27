"""AI Resume Builder routes.

Assembles resume content from the user's REAL profile/resume data, and
offers AI summary generation + bullet improvement.  The LLM is instructed
to use only provided facts; without an API key, a data-grounded template
fallback runs (clearly labeled demo mode).  Nothing is ever fabricated.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.agents.orchestrator import get_orchestrator
from app.ai import llm
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.ai import ImproveBulletRequest, SummaryRequest

router = APIRouter(prefix="/api/resume-builder", tags=["resume-builder"])

SUMMARY_SYSTEM_PROMPT = (
    "You are a professional resume writer. Write a 2-3 sentence professional "
    "summary using ONLY the candidate facts provided. Never add experience, "
    "skills, qualifications or achievements that are not in the data."
)


def _get_resume(db: Session, user_id: int, resume_id: int | None) -> Resume | None:
    query = db.query(Resume).filter(Resume.user_id == user_id)
    if resume_id:
        query = query.filter(Resume.id == resume_id)
    return query.order_by(Resume.created_at.desc()).first()


@router.get("")
def get_resume_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Assemble editable resume content from real profile + resume data."""
    profile = current_user.profile
    resume = _get_resume(db, current_user.id, None)
    extracted = (resume.extracted_data or {}) if resume else {}

    def merged(profile_value, extracted_key):
        if profile_value:
            return profile_value
        return extracted.get(extracted_key) or []

    return {
        "personal": {
            "full_name": current_user.full_name,
            "email": current_user.email,
            "phone": current_user.phone,
        },
        "summary": extracted.get("summary") or None,
        "education": {
            "degree": (profile.degree if profile else None) or extracted.get("degree"),
            "college": profile.college if profile else None,
            "graduation_year": (profile.graduation_year if profile else None)
                               or extracted.get("graduation_year"),
        },
        "technical_skills": merged(
            profile.technical_skills if profile else None, "technical_skills"),
        "soft_skills": merged(
            profile.soft_skills if profile else None, "soft_skills"),
        "projects": extracted.get("projects") or (
            profile.projects if profile else []) or [],
        "experience": (profile.work_experience if profile else []) or
                      extracted.get("experience") or [],
        "internships": (profile.internships if profile else []) or
                       extracted.get("internships") or [],
        "certifications": (profile.certifications if profile else []) or
                          extracted.get("certifications") or [],
        "achievements": (profile.achievements if profile else []) or
                        extracted.get("achievements") or [],
        "years_of_experience": (profile.work_experience_years if profile else 0)
                               or extracted.get("years_of_experience") or 0,
        "preferred_roles": (profile.preferred_roles if profile else []) or [],
        "source_resume": resume.original_filename if resume else None,
    }


def _fallback_summary(data: dict) -> str:
    """Build a truthful summary strictly from provided profile facts."""
    skills = ", ".join(data.get("technical_skills", [])[:6])
    degree = data.get("education", {}).get("degree")
    roles = data.get("preferred_roles", [])
    years = data.get("years_of_experience", 0)
    parts = []
    if degree:
        parts.append(f"{degree} professional")
    elif skills:
        parts.append("Skilled developer")
    else:
        parts.append("Early-career professional")
    if years:
        parts.append(f"with {years:g} year(s) of experience")
    if skills:
        parts.append(f"skilled in {skills}")
    if roles:
        parts.append(f"seeking {roles[0]} opportunities")
    return ", ".join(parts) + "."


@router.post("/summary")
def generate_summary(
    payload: SummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """AI-generated professional summary from the user's real data only."""
    data = get_resume_data(current_user, db)
    if not any([data["technical_skills"], data["education"].get("degree"),
                data["experience"], data["projects"]]):
        raise HTTPException(
            status_code=422,
            detail="Not enough profile data to generate a summary. "
                   "Fill your profile or upload a resume first.",
        )

    fallback = _fallback_summary(data)
    if not llm.is_enabled():
        return {"summary": fallback, "mode": "demo"}

    prompt = (
        f"Candidate facts (use ONLY these): {data}\n"
        f"Extra context from the user: {payload.extra_context or 'none'}\n"
        "Write the professional summary."
    )
    result = llm.generate(SUMMARY_SYSTEM_PROMPT, prompt, fallback)
    return {"summary": result["text"], "mode": result["mode"]}


@router.post("/improve-bullet")
def improve_bullet(
    payload: ImproveBulletRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Improve one resume bullet, optionally tailored to a target job."""
    resume = _get_resume(db, current_user.id, payload.resume_id)
    resume_text = resume.parsed_text if resume and resume.parsed_text else ""
    if not resume_text:
        # Without a resume we can still give generic bullet advice, but we
        # cannot rewrite against real content - the agent handles this.
        resume_text = payload.bullet

    job_dict = None
    if payload.job_id:
        job = db.query(Job).options(joinedload(Job.skills)).filter(
            Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        job_dict = {"id": job.id, "title": job.title,
                    "required_skills": [s.skill for s in job.skills]}

    return get_orchestrator().improve_resume(resume_text, job_dict, payload.bullet)