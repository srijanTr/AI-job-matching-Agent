"""Admin dashboard routes (role-protected)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.ai.matcher import semantic_similarity
from app.core.deps import Pagination, require_admin
from app.database.session import get_db
from app.models.job import Company, Job, JobMatch, JobSkill
from app.models.resume import Resume
from app.models.system import AdminLog
from app.models.tracker import Application
from app.models.user import User
from app.schemas.job import JobCreate
from app.services import job_service

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _log(db: Session, admin: User, action: str, details: dict | None = None):
    db.add(AdminLog(admin_id=admin.id, action=action, details=details or {}))


@router.get("/users")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    pagination = Pagination(page, page_size)
    total = db.query(func.count(User.id)).scalar() or 0
    users = db.query(User).order_by(User.created_at.desc()) \
              .offset(pagination.offset).limit(pagination.limit).all()
    return {
        "total": total,
        "items": [
            {"id": u.id, "email": u.email, "full_name": u.full_name,
             "role": u.role, "is_active": u.is_active, "created_at": u.created_at}
            for u in users
        ],
    }


@router.patch("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot deactivate an admin account.")
    user.is_active = not user.is_active
    _log(db, admin, "toggle_user_active", {"user_id": user_id, "is_active": user.is_active})
    db.commit()
    return {"user_id": user_id, "is_active": user.is_active}


@router.get("/jobs")
def list_all_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    pagination = Pagination(page, page_size)
    jobs, total = job_service.search_jobs(db, offset=pagination.offset, limit=pagination.limit)
    return {"total": total, "items": [job_service.job_to_out(j) for j in jobs]}


@router.post("/jobs", status_code=201)
def create_job(
    payload: JobCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(
        func.lower(Company.name) == payload.company_name.lower()
    ).first()
    if not company:
        company = Company(name=payload.company_name, source=payload.source)
        db.add(company)
        db.flush()

    job = Job(
        company_id=company.id,
        title=payload.title,
        description=payload.description,
        required_education=payload.required_education,
        min_experience_years=payload.min_experience_years,
        location=payload.location,
        work_mode=payload.work_mode,
        employment_type=payload.employment_type,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        application_deadline=payload.application_deadline,
        application_url=payload.application_url,
        source=payload.source,
    )
    db.add(job)
    db.flush()
    for skill in payload.required_skills:
        db.add(JobSkill(job_id=job.id, skill=skill))
    _log(db, admin, "create_job", {"title": payload.title})
    db.commit()
    db.refresh(job)
    return job_service.job_to_out(job)


@router.delete("/jobs/{job_id}")
def delete_job(
    job_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    job.status = "removed"  # soft delete preserves match history integrity
    _log(db, admin, "delete_job", {"job_id": job_id})
    db.commit()
    return {"message": "Job removed."}


@router.get("/analytics")
def system_analytics(db: Session = Depends(get_db)):
    matches, avg = (
        db.query(func.count(JobMatch.id), func.avg(JobMatch.overall_score))
        .join(Job).filter(Job.status == "active").one()
    )
    return {
        "total_users": db.query(func.count(User.id)).scalar() or 0,
        "active_users": db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0,
        "total_jobs": db.query(func.count(Job.id)).filter(Job.status == "active").scalar() or 0,
        "total_companies": db.query(func.count(Company.id)).scalar() or 0,
        "total_resumes": db.query(func.count(Resume.id)).scalar() or 0,
        "total_matches": matches,
        "total_applications": db.query(func.count(Application.id)).scalar() or 0,
        "avg_match_score": round(float(avg), 1) if avg is not None else None,
    }


@router.get("/duplicates")
def detect_duplicates(
    threshold: float = Query(0.85, ge=0, le=1),
    db: Session = Depends(get_db),
):
    """Duplicate job detection via company + role + location + description similarity."""
    jobs = db.query(Job).options(joinedload(Job.company)) \
             .filter(Job.status == "active").all()
    duplicates = []
    for i, a in enumerate(jobs):
        for b in jobs[i + 1:]:
            if a.company_id != b.company_id:
                continue
            text_a = f"{a.title} {a.location} {a.description[:800]}"
            text_b = f"{b.title} {b.location} {b.description[:800]}"
            sim = semantic_similarity(text_a, text_b)
            if sim >= threshold:
                duplicates.append({
                    "job_a": a.id, "job_b": b.id,
                    "title": a.title, "similarity": round(sim, 3),
                })
    return {"duplicates": duplicates, "threshold": threshold}