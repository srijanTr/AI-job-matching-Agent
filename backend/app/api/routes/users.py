"""User profile routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User, UserProfile
from app.schemas.user import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


def _profile_out(user: User) -> ProfileOut:
    profile: UserProfile = user.profile or UserProfile(user_id=user.id)
    return ProfileOut(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        education=profile.education,
        degree=profile.degree,
        college=profile.college,
        graduation_year=profile.graduation_year,
        technical_skills=profile.technical_skills or [],
        soft_skills=profile.soft_skills or [],
        languages_listed=profile.languages_listed or [],
        work_experience_years=profile.work_experience_years or 0,
        work_experience=profile.work_experience or [],
        internships=profile.internships or [],
        projects=profile.projects or [],
        certifications=profile.certifications or [],
        achievements=profile.achievements or [],
        preferred_roles=profile.preferred_roles or [],
        preferred_locations=profile.preferred_locations or [],
        expected_salary=profile.expected_salary,
        employment_type=profile.employment_type,
        work_mode_preference=profile.work_mode_preference,
        candidate_type=profile.candidate_type or "fresher",
        updated_at=profile.updated_at,
    )


@router.get("/profile", response_model=ProfileOut)
def get_profile(current_user: User = Depends(get_current_user)):
    return _profile_out(current_user)


@router.put("/profile", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.get(User, current_user.id)
    data = payload.model_dump(exclude_unset=True)

    if "full_name" in data and data["full_name"] is not None:
        user.full_name = data["full_name"]
    if "phone" in data:
        user.phone = data["phone"]

    profile = user.profile
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        db.flush()

    for field, value in data.items():
        if field in {"full_name", "phone"} or value is None:
            continue
        setattr(profile, field, value)

    db.commit()
    db.refresh(user)
    return _profile_out(user)


@router.delete("/account", status_code=200)
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete the user's account and all associated data (cascade)."""
    user = db.get(User, current_user.id)
    db.delete(user)  # relationships cascade to profile, resumes, matches, etc.
    db.commit()
    return {"message": "Account and all associated data deleted."}