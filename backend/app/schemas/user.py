"""User profile schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class ProfileOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    phone: str | None = None
    education: str | None = None
    degree: str | None = None
    college: str | None = None
    graduation_year: int | None = None
    technical_skills: list[str] = []
    soft_skills: list[str] = []
    languages_listed: list[str] = []
    work_experience_years: float = 0
    work_experience: list[dict] = []
    internships: list[dict] = []
    projects: list[dict] = []
    certifications: list[str] = []
    achievements: list[str] = []
    preferred_roles: list[str] = []
    preferred_locations: list[str] = []
    expected_salary: str | None = None
    employment_type: str | None = None
    work_mode_preference: Literal["remote", "hybrid", "onsite"] | None = None
    candidate_type: str = "fresher"
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    """All fields optional - partial updates supported."""

    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    education: str | None = None
    degree: str | None = None
    college: str | None = None
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    technical_skills: list[str] | None = None
    soft_skills: list[str] | None = None
    languages_listed: list[str] | None = None
    work_experience_years: float | None = Field(default=None, ge=0, le=60)
    work_experience: list[dict] | None = None
    internships: list[dict] | None = None
    projects: list[dict] | None = None
    certifications: list[str] | None = None
    achievements: list[str] | None = None
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    expected_salary: str | None = None
    employment_type: str | None = None
    work_mode_preference: Literal["remote", "hybrid", "onsite"] | None = None
    candidate_type: Literal["fresher", "experienced"] | None = None


class CandidateData(BaseModel):
    """Compact candidate view consumed by the matching engine."""

    degree: str | None = None
    technical_skills: list[str] = []
    soft_skills: list[str] = []
    projects: list = []
    years_of_experience: float = 0
    preferred_locations: list[str] = []
    work_mode_preference: str | None = None