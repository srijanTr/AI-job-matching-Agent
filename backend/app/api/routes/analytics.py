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
from app.models.tracker import APPLICATION_STATUSES, Application
from app.models.user import User
from app.services.matching_service import find_resume
from app.services.skill_gap_service import latest_gaps

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/dashboard")
def dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    uid = current_user.id

    total_jobs = db.query(func.count(Job.id)).filter(Job.status == "active").scalar() or 0
    # Matches with jobs that were removed later no longer count.
    recommended, avg_match, best_match = (
        db.query(func.count(JobMatch.id), func.avg(JobMatch.overall_score),
                 func.max(JobMatch.overall_score))
        .join(Job).filter(JobMatch.user_id == uid, Job.status == "active").one()
    )
    # "Saved" means the user has not applied yet.
    applied = db.query(func.count(Application.id)).filter(
        Application.user_id == uid, Application.status != "saved").scalar() or 0

    resume_count = db.query(func.count(Resume.id)).filter(Resume.user_id == uid).scalar() or 0
    # Matching uses the latest resume, so the dashboard describes that one too.
    resume = find_resume(db, uid)
    skill_total = db.query(func.count(ExtractedSkill.id)).filter(
        ExtractedSkill.resume_id == resume.id).scalar() if resume else 0

    gaps = latest_gaps(db, uid)
    learning_progress = []
    missing_total = 0
    for g in gaps:
        missing = {m["skill"] for m in g.missing_skills or []}
        total = len(missing)
        missing_total += total
        done = sum(1 for p in g.progress or []
                   if p["status"] == "completed" and p["skill"] in missing)
        learning_progress.append({
            "target_role": g.target_role,
            "completed": done,
            "total": total,
            "percent": round(100 * done / total, 1) if total else 100.0,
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
        "matches": db.query(func.count(JobMatch.id)).join(Job).filter(
            JobMatch.user_id == uid, JobMatch.created_at >= week_ago, Job.status == "active"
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
        "resume_quality_score": resume.quality_score if resume else None,
        "total_extracted_skills": skill_total,
        "missing_skills_across_goals": missing_total,
        "learning_progress": learning_progress,
        "interview_sessions": sessions,
        "interview_stage_applications": interviews,
        "application_status_distribution": status_distribution,
        "weekly_activity": weekly,
    }