"""Aggregated API router - mounts every module router under /api."""
from fastapi import APIRouter

from app.api.routes import (
 admin, ai, analytics, applications, auth, interview, jobs,
 matching, notifications, resume, resume_builder, skills, users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(resume.router)
api_router.include_router(resume_builder.router)
api_router.include_router(jobs.router)
api_router.include_router(matching.router)
api_router.include_router(skills.router)
api_router.include_router(ai.router)
api_router.include_router(interview.router)
api_router.include_router(applications.router)
api_router.include_router(analytics.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)