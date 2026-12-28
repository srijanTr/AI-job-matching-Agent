"""Skill-gap queries shared by the skills and analytics routes."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tracker import SkillGap


def _goal(target_role: str, job_id: int | None) -> tuple[str, int | None]:
    return target_role.strip().lower(), job_id


def latest_gaps(db: Session, user_id: int) -> list[SkillGap]:
    """The newest analysis of each goal, newest first."""
    rows = db.query(SkillGap).filter(SkillGap.user_id == user_id) \
             .order_by(SkillGap.created_at.desc(), SkillGap.id.desc()).all()
    newest: dict[tuple, SkillGap] = {}
    for row in rows:
        newest.setdefault(_goal(row.target_role, row.job_id), row)
    return list(newest.values())


def find_gap(db: Session, user_id: int, target_role: str, job_id: int | None) -> SkillGap | None:
    """The earlier analysis of the same goal, if there is one."""
    goal = _goal(target_role, job_id)
    return next((g for g in latest_gaps(db, user_id)
                 if _goal(g.target_role, g.job_id) == goal), None)
