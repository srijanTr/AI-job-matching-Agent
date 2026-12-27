"""Job discovery routes: list, search, detail, recommendations, save, similar."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.agents.orchestrator import get_orchestrator
from app.core.deps import get_current_user, Pagination
from app.database.session import get_db
from app.models.job import Job, SavedJob
from app.models.user import User
from app.services import job_service, matching_service

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _load(job_id: int, db: Session) -> Job:
    job = db.query(Job).options(
        joinedload(Job.company), joinedload(Job.skills)
    ).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get("")
def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pagination = Pagination(page, page_size)
    jobs, total = job_service.search_jobs(db, offset=pagination.offset, limit=pagination.limit)
    saved_ids = job_service.get_saved_job_ids(db, current_user.id)
    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "items": [job_service.job_to_out(j, saved_ids) for j in jobs],
    }


@router.get("/search")
def search_jobs(
    q: str = "",
    company: str = "",
    location: str = "",
    work_mode: str = "",
    employment_type: str = "",
    skill: str = "",
    min_salary: float | None = None,
    max_experience: float | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pagination = Pagination(page, page_size)
    jobs, total = job_service.search_jobs(
        db, q=q, company=company, location=location, work_mode=work_mode,
        employment_type=employment_type, skill=skill, min_salary=min_salary,
        max_experience=max_experience, offset=pagination.offset, limit=pagination.limit,
    )
    saved_ids = job_service.get_saved_job_ids(db, current_user.id)
    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "items": [job_service.job_to_out(j, saved_ids) for j in jobs],
    }


@router.get("/recommendations")
def recommendations(
    resume_id: int | None = None,
    top_n: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Personalized ranked recommendations from the real matching engine."""
    results = matching_service.rank_all_jobs(db, current_user, resume_id, top_n)
    saved_ids = job_service.get_saved_job_ids(db, current_user.id)
    for r in results:
        job = db.query(Job).options(joinedload(Job.company), joinedload(Job.skills)) \
                     .filter(Job.id == r["job_id"]).first()
        r["job"] = job_service.job_to_out(job, saved_ids) if job else None
    return {"recommendations": results}


@router.get("/{job_id}")
def job_detail(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = _load(job_id, db)
    saved_ids = job_service.get_saved_job_ids(db, current_user.id)
    return job_service.job_to_out(job, saved_ids)


@router.get("/{job_id}/similar")
def similar_jobs(
    job_id: int,
    limit: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Similar-job recommendations via TF-IDF semantic similarity."""
    from app.ai.matcher import similarity_batch

    job = _load(job_id, db)
    others = (
        db.query(Job).options(joinedload(Job.company), joinedload(Job.skills))
        .filter(Job.status == "active", Job.id != job_id)
        .all()
    )
    if not others:
        return {"items": []}
    reference = f"{job.title} {job.description}"
    sims = similarity_batch(reference, [f"{o.title} {o.description}" for o in others])
    ranked = sorted(zip(others, sims), key=lambda pair: pair[1], reverse=True)[:limit]
    saved_ids = job_service.get_saved_job_ids(db, current_user.id)
    return {
        "items": [
            {**job_service.job_to_out(o, saved_ids), "similarity": round(s, 4)}
            for o, s in ranked
        ]
    }


@router.post("/{job_id}/save", status_code=201)
def save_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = _load(job_id, db)
    existing = db.query(SavedJob).filter(
        SavedJob.user_id == current_user.id, SavedJob.job_id == job.id
    ).first()
    if existing:
        return {"message": "Job already saved.", "saved": True}
    db.add(SavedJob(user_id=current_user.id, job_id=job.id))
    db.commit()
    return {"message": "Job saved.", "saved": True}


@router.delete("/{job_id}/save")
def unsave_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(SavedJob).filter(
        SavedJob.user_id == current_user.id, SavedJob.job_id == job_id
    ).delete()
    db.commit()
    return {"message": "Job removed from saved.", "saved": False}