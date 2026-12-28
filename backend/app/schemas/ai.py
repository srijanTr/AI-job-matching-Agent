"""Schemas for resume analysis, chat, interview and skill-gap endpoints."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalyzeResponse(BaseModel):
    resume_id: int
    filename: str
    extracted: dict
    report: dict


class CompareResumesRequest(BaseModel):
    resume_ids: list[int] = Field(min_length=2, max_length=5)
    job_id: int


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    reply: str
    mode: str
    context_used: dict
    tools_used: list[str] = []
    recommended_jobs: list[dict] = []
    next_steps: list[str] = []


class CareerGuidanceRequest(BaseModel):
    question: str = Field(default="", max_length=2000)


class ResumeImprovementRequest(BaseModel):
    resume_id: int | None = None
    job_id: int | None = None
    bullet: str = Field(default="", max_length=2000)


class InterviewQuestionsRequest(BaseModel):
    role: str = Field(default="", max_length=255)
    category: str = Field(default="mixed", max_length=30)
    count: int = Field(default=5, ge=1, le=20)


class EvaluateAnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    sample_answer: str = Field(default="", max_length=4000)
    category: str = Field(default="technical", max_length=30)
    user_answer: str = Field(min_length=1, max_length=8000)
    role: str = Field(default="", max_length=255)


class GapAnalysisRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    job_id: int | None = None
    target_role: str = Field(default="", max_length=255)


class ProgressUpdate(BaseModel):
    skill_gap_id: int
    skill: str
    status: str = Field(pattern="^(not_started|in_progress|completed)$")


class MockAnswer(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    sample_answer: str = Field(default="", max_length=4000)
    category: str = Field(default="technical", max_length=30)
    user_answer: str = Field(min_length=1, max_length=8000)


class MockSubmitRequest(BaseModel):
    """Complete a mock interview: all questions answered at once."""

    role: str = Field(default="", max_length=255)
    answers: list[MockAnswer] = Field(min_length=1, max_length=20)


class SummaryRequest(BaseModel):
    resume_id: int | None = None
    extra_context: str = Field(default="", max_length=2000)


class ImproveBulletRequest(BaseModel):
    bullet: str = Field(min_length=1, max_length=2000)
    resume_id: int | None = None
    job_id: int | None = None