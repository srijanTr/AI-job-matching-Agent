"""In-app notification generation from real platform events.

Notifications are de-duplicated so the same event never spams a user:
  * new_match      - one per user/job pair above the score threshold
  * application_reminder - one per company while a follow-up is due
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.models.system import IS_MATCH, IS_REMINDER, Notification
from app.models.tracker import Application
from app.models.user import User

# Matches at or above this compatibility create a notification.
NEW_MATCH_THRESHOLD = 60.0


def _add_once(db: Session, columns: list[str], where, **values) -> int:
    """Insert unless this user already has it; the unique index decides, so
    requests running at the same time cannot add it twice."""
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    return len(db.execute(
        dialect.insert(Notification)
        .values(**values)
        .on_conflict_do_nothing(index_elements=columns, index_where=where)
        .returning(Notification.id)
    ).all())


def notify_new_matches(db: Session, user: User, results: list[dict]) -> int:
    """Create de-duplicated 'new match' notifications for strong matches."""
    created = 0
    for result in results:
        job_id = result.get("job_id")
        score = result.get("overall_score")
        if not job_id or score is None or score < NEW_MATCH_THRESHOLD:
            continue
        created += _add_once(
            db, ["user_id", "link"], IS_MATCH,
            user_id=user.id,
            type="new_match",
            title=f"New match: {result.get('job_title', 'Job')} ({score}%)",
            message=(
                f"Your compatibility is {score}% for "
                f"{result.get('job_title', 'a role')} at "
                f"{result.get('company_name', 'a company')}. "
                f"{len(result.get('missing_skills', []))} skill gap(s) identified - "
                "check the match explanation for details."
            ),
            link=f"/jobs/{job_id}",
        )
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
        created += _add_once(
            db, ["user_id", "title"], IS_REMINDER,
            user_id=user.id,
            type="application_reminder",
            title=f"Follow up with {application.company_name}",
            message=(
                f"Your '{application.status}' application for {application.job_title} "
                f"at {application.company_name} has a follow-up due "
                f"({application.follow_up_date})."
            ),
            link="/applications",
        )
    if created:
        db.commit()
    return created