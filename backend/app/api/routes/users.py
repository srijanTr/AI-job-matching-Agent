"""User profile routes."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.user import User, UserPicture, UserProfile
from app.schemas.user import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/users", tags=["users"])

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_PICTURE_BYTES = 2 * 1024 * 1024  # 2 MB


def _is_image(content: bytes) -> bool:
    """Check the first bytes, because the file name can say anything."""
    return (content.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))
            or (content[:4] == b"RIFF" and content[8:12] == b"WEBP"))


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
        if field in {"full_name", "phone"}:
            continue
        if value is None and not UserProfile.__table__.c[field].nullable:
            continue
        setattr(profile, field, value)

    db.commit()
    db.refresh(user)
    return _profile_out(user)


@router.post("/profile-picture", status_code=status.HTTP_201_CREATED)
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a profile picture (jpg/png/webp, max 2 MB)."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported image type '{suffix}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}",
        )

    content = file.file.read(MAX_PICTURE_BYTES + 1)
    if len(content) > MAX_PICTURE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 2 MB limit.")
    if not content:
        raise HTTPException(status_code=422, detail="Uploaded image is empty.")
    if not _is_image(content):
        raise HTTPException(status_code=415, detail="This file is not a JPG, PNG or WEBP image.")

    media_type = {".png": "image/png", ".webp": "image/webp"}.get(suffix, "image/jpeg")
    db.merge(UserPicture(user_id=current_user.id, media_type=media_type, content=content))
    user = db.get(User, current_user.id)
    user.profile_picture = "db"  # marker: the bytes live in user_pictures
    db.commit()
    return {"message": "Profile picture updated.", "has_picture": True}


@router.get("/profile-picture")
def get_profile_picture(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve the user's profile picture (authenticated - never public)."""
    picture = db.get(UserPicture, current_user.id)
    if picture is None:
        raise HTTPException(status_code=404, detail="No profile picture set.")
    return Response(content=picture.content, media_type=picture.media_type)


@router.delete("/profile-picture")
def delete_profile_picture(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.get(User, current_user.id)
    picture = db.get(UserPicture, current_user.id)
    if picture is not None:
        db.delete(picture)
    user.profile_picture = None
    db.commit()
    return {"message": "Profile picture removed.", "has_picture": False}


@router.delete("/account", status_code=200)
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete the user's account and all associated data (cascade)."""
    user = db.get(User, current_user.id)
    files = [resume.stored_path for resume in user.resumes]
    db.delete(user)  # relationships cascade to profile, resumes, matches, etc.
    db.commit()
    for path in filter(None, files):
        Path(path).unlink(missing_ok=True)
    return {"message": "Account and all associated data deleted."}