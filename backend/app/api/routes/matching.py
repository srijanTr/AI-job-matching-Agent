"""Job matching routes: analyze, results, compare."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_own_resume
from app.database.session import get_db
from app.models.job import Job, JobMatch
from app.models.user import User
from app.services import job_service, matching_service
from app.services import notification_service

router = APIRouter(prefix="/api/matching", tags=["matching"])


def _check_candidate(db: Session, user: User, resume_id: int | None) -> None:
    require_own_resume(db, user, resume_id)
    if not matching_service.has_match_data(db, user, resume_id):
        raise HTTPException(
            status_code=422, detail="Upload a resume or add skills to your profile first.")


class AnalyzeRequest(BaseModel):
    job_id: int
    resume_id: int | None = None


@router.post("/analyze")
def analyze_match(
    payload: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run the full explainable matching pipeline for one user/job pair."""
    job = db.query(Job).options(
        joinedload(Job.company), joinedload(Job.skills)
    ).filter(Job.id == payload.job_id, Job.status == "active").first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or inactive.")
    _check_candidate(db, current_user, payload.resume_id)
    result = matching_service.run_match(db, current_user, job, resume_id=payload.resume_id)
    result["job_id"] = job.id
    result["job_title"] = job.title
    result["company_name"] = job.company.name if job.company else ""

    # Generate a de-duplicated in-app notification for strong matches.
    notification_service.notify_new_matches(db, current_user, [result])
    return result


@router.get("/results")
def match_results(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Persisted matches with active jobs, newest first, with job context."""
    query = db.query(JobMatch).join(Job).filter(
        JobMatch.user_id == current_user.id, Job.status == "active"
    ).order_by(JobMatch.created_at.desc(), JobMatch.overall_score.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for row in rows:
        job = db.query(Job).options(
            joinedload(Job.company), joinedload(Job.skills)
        ).filter(Job.id == row.job_id).first()
        items.append({
            "match_id": row.id,
            "job_id": row.job_id,
            "job_title": job.title if job else None,
            "company_name": job.company.name if job and job.company else None,
            "overall_score": row.overall_score,
            "component_scores": row.component_scores,
            "matched_skills": row.matched_skills,
            "partial_skills": row.partial_skills,
            "missing_skills": row.missing_skills,
            "explanation": row.explanation,
            "recommendations": row.recommendations,
            "created_at": row.created_at,
        })
    return {"total": total, "page": page, "page_size": page_size, "items": items}


class CompareJobsRequest(BaseModel):
    job_ids: list[int] = Field(min_length=2, max_length=10)
    resume_id: int | None = None


@router.post("/compare")
def compare_jobs(
    payload: CompareJobsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare the candidate against several jobs side by side."""
    _check_candidate(db, current_user, payload.resume_id)
    comparisons = []
    for job_id in dict.fromkeys(payload.job_ids):
        job = db.query(Job).options(
            joinedload(Job.company), joinedload(Job.skills)
        ).filter(Job.id == job_id, Job.status == "active").first()
        if not job:
            continue
        result = matching_service.run_match(db, current_user, job, resume_id=payload.resume_id)
        comparisons.append({
            "job_id": job.id,
            "job_title": job.title,
            "company_name": job.company.name if job.company else "",
            "overall_score": result["overall_score"],
            "matched_skills": result["matched_skills"],
            "missing_skills": result["missing_skills"],
            "explanation": result["explanation"],
        })
    comparisons.sort(key=lambda c: c["overall_score"], reverse=True)
    return {"comparisons": comparisons}