"""Skill gap analysis and learning roadmap routes."""
from __future__ import annotations

import datetime as dt
from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.ai.matcher import compare_skills, merge_skills
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.job import Job
from app.models.tracker import SkillGap
from app.models.user import User
from app.schemas.ai import GapAnalysisRequest, ProgressUpdate
from app.services import matching_service
from app.services.skill_gap_service import find_gap, latest_gaps

router = APIRouter(prefix="/api/skills", tags=["skills"])

# Priority heuristic: advanced-level gaps first (they matter most for the
# target role), then intermediate, then beginner.  Transparent and simple.
PRIORITY_ORDER = {"advanced": 0, "intermediate": 1, "beginner": 2}


def _learning_resources(skill: str) -> list[dict]:
    """Grounded learning-resource suggestions for one skill."""
    from app.ai.taxonomy import skill_info

    info = skill_info(skill)
    level = info["level"] if info else "beginner"
    return [
        {
            "title": f"Official {skill} tutorial",
            "url": f"https://www.google.com/search?q={quote_plus(skill)}+official+tutorial",
            "provider": "web",
            "level": level,
        },
        {
            "title": f"{skill} courses on Coursera",
            "url": f"https://www.coursera.org/search?query={quote_plus(skill)}",
            "provider": "Coursera",
            "level": level,
        },
    ]


def _build_roadmap(missing: list[dict]) -> list[dict]:
    """Weekly plan: 2 skills/week, basics first (JavaScript before React)."""
    missing = sorted(missing, key=lambda m: m["priority"], reverse=True)
    roadmap = []
    week = 1
    for i in range(0, len(missing), 2):
        batch = missing[i:i + 2]
        roadmap.append({
            "week": week,
            "focus_skills": [m["skill"] for m in batch],
            "goal": (
                "Complete a small hands-on project demonstrating "
                f"{', '.join(m['skill'] for m in batch)}."
            ),
            "resources": [r for m in batch for r in _learning_resources(m["skill"])][:4],
        })
        week += 1
    return roadmap


def _classify(skill: str) -> dict:
    from app.ai.taxonomy import skill_info

    info = skill_info(skill) or {}
    return {
        "skill": skill,
        "priority": PRIORITY_ORDER.get(info.get("level", "beginner"), 2),
        "level": info.get("level", "beginner"),
    }


def _resolve_requirements(payload: GapAnalysisRequest, db: Session) -> tuple[str, list[str], int | None]:
    """Resolve target role + required skills from a job or role name."""
    if payload.job_id is not None:
        job = db.query(Job).options(joinedload(Job.skills)).filter(
            Job.id == payload.job_id, Job.status == "active"
        ).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        return job.title, [s.skill for s in job.skills], job.id

    if payload.target_role:
        jobs = db.query(Job).options(joinedload(Job.skills)).filter(
            Job.title.icontains(payload.target_role, autoescape=True), Job.status == "active"
        ).order_by(Job.id).all()
        required = merge_skills(*([s.skill for s in j.skills] for j in jobs))
        if not required:
            raise HTTPException(
                status_code=404,
                detail="No active jobs found for this role to derive required skills.",
            )
        return payload.target_role, required, None

    raise HTTPException(status_code=422, detail="Provide job_id or target_role.")


@router.post("/gap-analysis")
def gap_analysis(
    payload: GapAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare candidate skills against a job or a target role."""
    candidate = matching_service.build_candidate_dict(db, current_user)
    candidate_skills = candidate["technical_skills"] + candidate["soft_skills"]
    target_role, required, job_id = _resolve_requirements(payload, db)

    cmp = compare_skills(candidate_skills, required)
    missing = sorted((_classify(s) for s in cmp["missing"]), key=lambda m: m["priority"])
    gap_pct = round(100 * len(missing) / max(len(required), 1), 1)

    # Analyzing the same goal again updates it and keeps the learning progress.
    gap = find_gap(db, current_user.id, target_role, job_id)
    if gap is None:
        gap = SkillGap(user_id=current_user.id, job_id=job_id, target_role=target_role, progress=[])
        db.add(gap)
    gap.matched_skills = cmp["matched"]
    gap.missing_skills = missing
    gap.partial_skills = cmp["partial"]
    gap.gap_percentage = gap_pct
    gap.roadmap = _build_roadmap(missing)
    gap.created_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(gap)
    return {
        "skill_gap_id": gap.id,
        "target_role": target_role,
        "matched_skills": cmp["matched"],
        "partial_skills": cmp["partial"],
        "missing_skills": missing,
        "gap_percentage": gap_pct,
        "roadmap": gap.roadmap,
        "progress": gap.progress,
    }


@router.get("/roadmap")
def get_roadmap(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gaps = latest_gaps(db, current_user.id)
    return [
        {
            "skill_gap_id": g.id,
            "target_role": g.target_role,
            "gap_percentage": g.gap_percentage,
            "roadmap": g.roadmap,
            "progress": g.progress,
            "created_at": g.created_at,
        }
        for g in gaps
    ]


@router.post("/progress")
def update_progress(
    payload: ProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gap = db.query(SkillGap).filter(
        SkillGap.id == payload.skill_gap_id, SkillGap.user_id == current_user.id
    ).first()
    if not gap:
        raise HTTPException(status_code=404, detail="Skill gap analysis not found.")
    if payload.skill not in {m["skill"] for m in gap.missing_skills or []}:
        raise HTTPException(status_code=422, detail="This skill is not part of the analysis.")
    progress = {p["skill"]: p["status"] for p in (gap.progress or [])}
    progress[payload.skill] = payload.status
    gap.progress = [{"skill": s, "status": st} for s, st in progress.items()]
    db.commit()
    completed = sum(1 for st in progress.values() if st == "completed")
    return {
        "progress": gap.progress,
        "completed_skills": completed,
        "total_missing": len(gap.missing_skills or []),
    }