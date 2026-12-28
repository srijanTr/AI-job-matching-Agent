"""Job application tracker routes (Kanban-style lifecycle)."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.job import Job
from app.models.tracker import APPLICATION_STATUSES, Application
from app.models.user import User
from app.schemas.job import ApplicationCreate, ApplicationOut, ApplicationUpdate
from app.services import notification_service

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _apply(application: Application, data: dict) -> None:
    for field, value in data.items():
        setattr(application, field, value)
    if application.status == "saved":
        application.applied_date = None
    elif application.applied_date is None:
        application.applied_date = dt.date.today()


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    status: str = Query("", description="Filter by status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Lazily generate follow-up reminder notifications for due dates.
    notification_service.notify_due_reminders(db, current_user)

    query = db.query(Application).filter(Application.user_id == current_user.id)
    if status:
        if status not in APPLICATION_STATUSES:
            raise HTTPException(status_code=422, detail=f"Invalid status. Use: {APPLICATION_STATUSES}")
        query = query.filter(Application.status == status)
    return query.order_by(Application.updated_at.desc(), Application.id.desc()).all()


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(
    payload: ApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Track an application.  Tracking the same job again updates its card."""
    data = payload.model_dump(exclude_unset=True)
    application = None
    if payload.job_id is not None:
        if db.get(Job, payload.job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        application = db.query(Application).filter(
            Application.user_id == current_user.id, Application.job_id == payload.job_id
        ).first()
    if application is None:
        application = Application(user_id=current_user.id)
        db.add(application)
    data["status"] = payload.status
    _apply(application, data)
    db.commit()
    db.refresh(application)
    return application


@router.patch("/{application_id}/update-status", response_model=ApplicationOut)
def update_status(
    application_id: int,
    payload: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    application = db.query(Application).filter(
        Application.id == application_id, Application.user_id == current_user.id
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") is None:
        data.pop("status", None)
    _apply(application, data)
    db.commit()
    db.refresh(application)
    return application


@router.delete("/{application_id}")
def delete_application(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    application = db.query(Application).filter(
        Application.id == application_id, Application.user_id == current_user.id
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    db.delete(application)
    db.commit()
    return {"message": "Application deleted."}