"""Job, company, application and tracker schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class CompanyOut(BaseModel):
    id: int
    name: str
    website: str | None = None
    industry: str | None = None
    location: str | None = None
    source: str = "manual"

    model_config = {"from_attributes": True}


class JobOut(BaseModel):
    id: int
    title: str
    description: str
    company: CompanyOut
    required_skills: list[str] = []
    required_education: str | None = None
    min_experience_years: float = 0
    location: str = ""
    work_mode: str = "onsite"
    employment_type: str = "full-time"
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = "USD"
    posted_date: datetime | None = None
    application_deadline: date | None = None
    application_url: str | None = None
    source: str = "sample"
    status: str = "active"
    is_expired: bool = False
    is_saved: bool = False

    model_config = {"from_attributes": True}


class JobCreate(BaseModel):
    """Admin-only job creation payload."""

    company_name: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=20)
    required_skills: list[str] = []
    required_education: str | None = None
    min_experience_years: float = Field(default=0, ge=0, le=40)
    location: str = ""
    work_mode: Literal["remote", "hybrid", "onsite"] = "onsite"
    employment_type: str = "full-time"
    salary_min: float | None = None
    salary_max: float | None = None
    application_deadline: date | None = None
    application_url: str | None = None
    source: Literal["manual", "api"] = "manual"


class MatchResultOut(BaseModel):
    job_id: int | None = None
    job_title: str | None = None
    company_name: str | None = None
    overall_score: float
    component_scores: dict
    matched_skills: list[str]
    partial_skills: list[str]
    missing_skills: list[str]
    explanation: str
    recommendations: list[str]
    disclaimer: str


class ApplicationCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    job_title: str = Field(min_length=1, max_length=255)
    job_id: int | None = None
    status: Literal["saved", "applied", "assessment", "interview", "offer", "rejected"] = "applied"
    applied_date: date | None = None
    notes: str | None = None
    follow_up_date: date | None = None


class ApplicationUpdate(BaseModel):
    status: Literal["saved", "applied", "assessment", "interview", "offer", "rejected"] | None = None
    notes: str | None = None
    follow_up_date: date | None = None


class ApplicationOut(BaseModel):
    id: int
    job_id: int | None = None
    company_name: str
    job_title: str
    status: str
    applied_date: date | None = None
    notes: str | None = None
    follow_up_date: date | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}