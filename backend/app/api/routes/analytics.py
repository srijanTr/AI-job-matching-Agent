"""Analytics dashboard - every stat computed from real database records."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.ai import InterviewSession
from app.models.job import Job, JobMatch, SavedJob
from app.models.resume import ExtractedSkill, Resume
from app.models.tracker import APPLICATION_STATUSES, Application, SkillGap
from app.models.user import User

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/dashboard")
def dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    uid = current_user.id

    total_jobs = db.query(func.count(Job.id)).filter(Job.status == "active").scalar() or 0
    recommended = db.query(func.count(JobMatch.id)).filter(JobMatch.user_id == uid).scalar() or 0
    applied = db.query(func.count(Application.id)).filter(Application.user_id == uid).scalar() or 0

    avg_match = db.query(func.avg(JobMatch.overall_score)) \
                  .filter(JobMatch.user_id == uid).scalar()
    best_match = db.query(func.max(JobMatch.overall_score)) \
                   .filter(JobMatch.user_id == uid).scalar()

    resume_count = db.query(func.count(Resume.id)).filter(Resume.user_id == uid).scalar() or 0
    quality = db.query(func.max(Resume.quality_score)) \
                .filter(Resume.user_id == uid).scalar()

    skill_total = db.query(func.count(ExtractedSkill.id)) \
                    .filter(ExtractedSkill.user_id == uid).scalar() or 0

    gaps = db.query(SkillGap).filter(SkillGap.user_id == uid).all()
    learning_progress = []
    missing_total = 0
    for g in gaps:
        missing_total += len(g.missing_skills or [])
        done = sum(1 for p in (g.progress or []) if p.get("status") == "completed")
        total = max(len(g.missing_skills or []), 1)
        learning_progress.append({
            "target_role": g.target_role,
            "completed": done,
            "total": total,
            "percent": round(100 * done / total, 1),
        })

    status_distribution = {
        status: db.query(func.count(Application.id)).filter(
            Application.user_id == uid, Application.status == status
        ).scalar() or 0
        for status in APPLICATION_STATUSES
    }

    interviews = status_distribution.get("interview", 0) + status_distribution.get("offer", 0)
    sessions = db.query(func.count(InterviewSession.id)) \
                 .filter(InterviewSession.user_id == uid).scalar() or 0

    # Weekly activity: applications + matches created in the last 7 days.
    week_ago = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    weekly = {
        "applications": db.query(func.count(Application.id)).filter(
            Application.user_id == uid, Application.created_at >= week_ago
        ).scalar() or 0,
        "matches": db.query(func.count(JobMatch.id)).filter(
            JobMatch.user_id == uid, JobMatch.created_at >= week_ago
        ).scalar() or 0,
    }

    saved = db.query(func.count(SavedJob.id)).filter(SavedJob.user_id == uid).scalar() or 0

    return {
        "total_available_jobs": total_jobs,
        "total_recommended": recommended,
        "total_applied": applied,
        "total_saved": saved,
        "average_match_score": round(float(avg_match), 1) if avg_match is not None else None,
        "highest_match_score": round(float(best_match), 1) if best_match is not None else None,
        "resume_count": resume_count,
        "resume_quality_score": quality,
        "total_extracted_skills": skill_total,
        "missing_skills_across_goals": missing_total,
        "learning_progress": learning_progress,
        "interview_sessions": sessions,
        "interview_stage_applications": interviews,
        "application_status_distribution": status_distribution,
        "weekly_activity": weekly,
    }