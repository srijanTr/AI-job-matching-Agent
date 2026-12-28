"""Job, company, application and tracker schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    salary_currency: str = "INR"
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

    model_config = ConfigDict(str_strip_whitespace=True)

    company_name: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=20)
    required_skills: list[Annotated[str, Field(max_length=100)]] = []
    required_education: str | None = Field(default=None, max_length=255)
    min_experience_years: float = Field(default=0, ge=0, le=40)
    location: str = Field(default="", max_length=255)
    work_mode: Literal["remote", "hybrid", "onsite"] = "onsite"
    employment_type: str = Field(default="full-time", max_length=30)
    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    application_deadline: date | None = None
    application_url: str | None = Field(default=None, max_length=1000, pattern="^https?://")
    source: Literal["manual", "api"] = "manual"

    @field_validator("required_skills")
    @classmethod
    def _unique_skills(cls, skills: list[str]) -> list[str]:
        """Drop blanks and repeats, whatever their case."""
        unique: dict[str, str] = {}
        for skill in filter(None, skills):
            unique.setdefault(skill.lower(), skill)
        return list(unique.values())

    @model_validator(mode="after")
    def _salary_range(self):
        if None not in (self.salary_min, self.salary_max) and self.salary_min > self.salary_max:
            raise ValueError("salary_min must not be larger than salary_max.")
        return self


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
    model_config = ConfigDict(str_strip_whitespace=True)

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