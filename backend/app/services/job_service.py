"""Job query/serialization helpers shared by API routes and services."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models.job import Company, Job, JobSkill, SavedJob


def job_to_dict(job: Job) -> dict:
    """Compact dict consumed by the matching/recommendation engine."""
    return {
        "id": job.id,
        "title": job.title,
        "description": job.description,
        "required_skills": [s.skill for s in job.skills],
        "required_education": job.required_education,
        "min_experience_years": job.min_experience_years,
        "max_experience_years": job.max_experience_years,
        "location": job.location,
        "work_mode": job.work_mode,
        "company_name": job.company.name if job.company else "",
    }


def job_to_out(job: Job, saved_job_ids: set[int] | None = None) -> dict:
    """Full API representation including company, skills and save-state."""
    return {
        "id": job.id,
        "title": job.title,
        "description": job.description,
        "company": {
            "id": job.company.id,
            "name": job.company.name,
            "website": job.company.website,
            "industry": job.company.industry,
            "location": job.company.location,
            "source": job.company.source,
        } if job.company else None,
        "required_skills": [s.skill for s in job.skills],
        "required_education": job.required_education,
        "min_experience_years": job.min_experience_years,
        "location": job.location,
        "work_mode": job.work_mode,
        "employment_type": job.employment_type,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "posted_date": job.posted_date,
        "application_deadline": job.application_deadline,
        "application_url": job.application_url,
        "source": job.source,
        "status": job.status,
        "is_expired": job.is_expired or bool(
            job.application_deadline and job.application_deadline < dt.date.today()),
        "is_saved": job.id in (saved_job_ids or set()),
    }


def search_jobs(
    db: Session,
    q: str = "",
    company: str = "",
    location: str = "",
    work_mode: str = "",
    employment_type: str = "",
    skill: str = "",
    min_salary: float | None = None,
    max_experience: float | None = None,
    offset: int = 0,
    limit: int = 20,
) -> tuple[list[Job], int]:
    """Filtered job search over active listings.  Returns (jobs, total)."""
    query = db.query(Job).options(joinedload(Job.company), joinedload(Job.skills))
    query = query.filter(Job.status == "active")

    # autoescape: "%" and "_" typed by the user are ordinary characters.
    if q:
        query = query.filter(or_(
            Job.title.icontains(q.strip(), autoescape=True),
            Job.description.icontains(q.strip(), autoescape=True),
        ))
    if company:
        query = query.filter(
            Job.company.has(Company.name.icontains(company.strip(), autoescape=True)))
    if location:
        query = query.filter(Job.location.icontains(location.strip(), autoescape=True))
    if work_mode:
        query = query.filter(Job.work_mode == work_mode)
    if employment_type:
        query = query.filter(Job.employment_type == employment_type)
    if skill:
        query = query.filter(
            Job.skills.any(JobSkill.skill.icontains(skill.strip(), autoescape=True)))
    if min_salary is not None:
        query = query.filter(or_(Job.salary_max >= min_salary, Job.salary_max.is_(None)))
    if max_experience is not None:
        query = query.filter(Job.min_experience_years <= max_experience)

    total = query.count()
    jobs = query.order_by(Job.posted_date.desc().nullslast(), Job.id.desc()) \
                 .offset(offset).limit(limit).all()
    return jobs, total


def get_saved_job_ids(db: Session, user_id: int) -> set[int]:
    rows = db.query(SavedJob.job_id).filter(SavedJob.user_id == user_id).all()
    return {row[0] for row in rows}