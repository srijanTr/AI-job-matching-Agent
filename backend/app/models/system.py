"""Notification and admin-log ORM models."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean, ForeignKey, Index, Integer, String, Text, JSON, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.database.types import UtcDateTime


# One alert per job, and one reminder per title, for each user.
IS_MATCH = text("type = 'new_match'")
IS_REMINDER = text("type = 'application_reminder'")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("uq_notifications_match", "user_id", "link", unique=True,
              sqlite_where=IS_MATCH, postgresql_where=IS_MATCH),
        Index("uq_notifications_reminder", "user_id", "title", unique=True,
              sqlite_where=IS_REMINDER, postgresql_where=IS_REMINDER),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    type: Mapped[str] = mapped_column(String(50), default="info")
    # new_match | application_reminder | interview_reminder | learning |
    # resume_improvement | info
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        UtcDateTime, server_default=func.now(), nullable=False
    )


class AdminLog(Base):
    __tablename__ = "admin_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(
        UtcDateTime, server_default=func.now(), nullable=False
    )