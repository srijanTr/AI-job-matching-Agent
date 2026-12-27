"""In-app notification generation from real platform events.

Notifications are de-duplicated so the same event never spams a user:
  * new_match      - one per user/job pair above the score threshold
  * application_reminder - one per company while a follow-up is due
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Session

from app.models.system import Notification
from app.models.tracker import Application
from app.models.user import User

# Matches at or above this compatibility create a notification.
NEW_MATCH_THRESHOLD = 60.0


def _exists(db: Session, user_id: int, ntype: str,
            link: str | None = None, title: str | None = None) -> bool:
    query = db.query(Notification).filter(
        Notification.user_id == user_id, Notification.type == ntype
    )
    if link is not None:
        query = query.filter(Notification.link == link)
    if title is not None:
        query = query.filter(Notification.title == title)
    return query.first() is not None


def notify_new_matches(db: Session, user: User, results: list[dict]) -> int:
    """Create de-duplicated 'new match' notifications for strong matches."""
    created = 0
    for result in results:
        job_id = result.get("job_id")
        score = result.get("overall_score")
        if not job_id or score is None or score < NEW_MATCH_THRESHOLD:
            continue
        link = f"/jobs/{job_id}"
        if _exists(db, user.id, "new_match", link=link):
            continue
        db.add(Notification(
            user_id=user.id,
            type="new_match",
            title=f"New match: {result.get('job_title', 'Job')} ({score}%)",
            message=(
                f"You are a {score}% compatibility match for "
                f"{result.get('job_title', 'a role')} at "
                f"{result.get('company_name', 'a company')}. "
                f"{len(result.get('missing_skills', []))} skill gap(s) identified - "
                "check the match explanation for details."
            ),
            link=link,
        ))
        created += 1
    if created:
        db.commit()
    return created


def notify_due_reminders(db: Session, user: User) -> int:
    """Remind users about tracked applications with a due follow-up date."""
    today = dt.date.today()
    due = (
        db.query(Application)
        .filter(
            Application.user_id == user.id,
            Application.follow_up_date.isnot(None),
            Application.follow_up_date <= today,
            Application.status.in_(["applied", "assessment", "interview"]),
        )
        .all()
    )
    created = 0
    for application in due:
        title = f"Follow up with {application.company_name}"
        if _exists(db, user.id, "application_reminder", title=title):
            continue
        db.add(Notification(
            user_id=user.id,
            type="application_reminder",
            title=title,
            message=(
                f"Your '{application.status}' application for {application.job_title} "
                f"at {application.company_name} has a follow-up due "
                f"({application.follow_up_date})."
            ),
            link="/applications",
        ))
        created += 1
    if created:
        db.commit()
    return created