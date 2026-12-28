"""Resume and extracted-skill ORM models."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Float, ForeignKey, Integer, String, Text, JSON, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.database.types import UtcDateTime


class Resume(Base):
    """An uploaded resume file plus its parsed content and analysis report."""

    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)  # pdf | docx
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="uploaded")  # uploaded|parsed|analyzed|failed
    parsed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_data: Mapped[dict] = mapped_column(JSON, default=dict)   # structured candidate data
    analysis_report: Mapped[dict] = mapped_column(JSON, default=dict)  # quality report
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0-100
    created_at: Mapped[dt.datetime] = mapped_column(
        UtcDateTime, server_default=func.now(), nullable=False
    )

    user = relationship("User", back_populates="resumes")  # type: ignore[name-defined]
    extracted_skills = relationship(
        "ExtractedSkill", back_populates="resume", cascade="all, delete-orphan"
    )


class ExtractedSkill(Base):
    """A skill extracted from a resume (or declared in a profile)."""

    __tablename__ = "extracted_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=True
    )
    skill_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(30), default="technical")  # technical|soft|language
    source: Mapped[str] = mapped_column(String(20), default="resume")       # resume|profile
    created_at: Mapped[dt.datetime] = mapped_column(
        UtcDateTime, server_default=func.now(), nullable=False
    )

    resume = relationship("Resume", back_populates="extracted_skills")