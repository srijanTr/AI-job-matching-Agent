"""ORM models package - re-exports every model for convenient imports."""
from app.models.user import User, UserProfile
from app.models.resume import Resume, ExtractedSkill
from app.models.job import Company, Job, JobSkill, JobMatch, SavedJob, JobView
from app.models.tracker import (
    Application, SkillGap, LearningResource, APPLICATION_STATUSES,
)
from app.models.ai import ChatHistory, InterviewSession
from app.models.system import Notification, AdminLog

__all__ = [
    "User", "UserProfile", "Resume", "ExtractedSkill",
    "Company", "Job", "JobSkill", "JobMatch", "SavedJob", "JobView",
    "Application", "SkillGap", "LearningResource", "APPLICATION_STATUSES",
    "ChatHistory", "InterviewSession", "Notification", "AdminLog",
]