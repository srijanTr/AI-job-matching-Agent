"""Authentication routes: register, login, logout, forgot/reset password."""
from __future__ import annotations

import datetime as dt
import hashlib
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    create_access_token, hash_password, password_strength_issues, verify_password,
)
from app.database.session import get_db
from app.models.auth import PasswordResetToken
from app.models.user import User, UserProfile
from app.schemas.auth import (
    ForgotPasswordRequest, LoginRequest, MessageResponse, RegisterRequest,
    ResetPasswordRequest, TokenResponse, UserOut,
)
from app.services.email_service import email_enabled, send_email

logger = logging.getLogger(__name__)

# Rate limiting guards credential-stuffing / brute-force attempts.
router = APIRouter(
    prefix="/api/auth", tags=["auth"],
    dependencies=[Depends(enforce_auth_rate_limit)],
)

RESET_TOKEN_MINUTES = 15
RESET_REQUESTED = "If an account exists for this email, a reset token has been issued."


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    issues = password_strength_issues(payload.password)
    if issues:
        raise HTTPException(status_code=422, detail=" ".join(issues))

    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        hashed_password=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    db.flush()  # get user.id
    db.add(UserProfile(user_id=user.id))
    db.commit()

    token = create_access_token(str(user.id), user.role)
    return TokenResponse(access_token=token, role=user.role)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        # Same error for unknown email and wrong password (no user enumeration).
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")
    token = create_access_token(str(user.id), user.role)
    return TokenResponse(access_token=token, role=user.role)


@router.post("/logout", response_model=MessageResponse)
def logout(_user: User = Depends(get_current_user)):
    # JWTs are stateless; the client discards the token.  A production
    # deployment would add the token to a denylist (e.g. Redis) here.
    return MessageResponse(message="Logged out. Please discard your access token.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    can_deliver = email_enabled() or settings.env != "production"
    if not can_deliver:
        logger.warning("Password reset requested but SMTP is not configured.")
    # Never reveal whether an email exists.
    if user is None or not can_deliver:
        return MessageResponse(message=RESET_REQUESTED)

    token = secrets.token_urlsafe(24)
    db.merge(PasswordResetToken(
        user_id=user.id,
        token_hash=_hash_token(token),
        expires_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=RESET_TOKEN_MINUTES),
    ))
    db.commit()

    if email_enabled():
        try:
            send_email(
                user.email,
                "Your password reset token",
                f"Your reset token is:\n\n{token}\n\nIt expires in {RESET_TOKEN_MINUTES} "
                "minutes. If you did not ask for this, ignore this email.",
            )
        except Exception:
            logger.exception("Could not send the password reset email.")
        return MessageResponse(message=RESET_REQUESTED)

    # Local development only: production never returns the token.
    return MessageResponse(
        message=(
            "Reset token issued. DEMO MODE: token is returned below because no "
            f"email service is configured. Token: {token}"
        )
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    issues = password_strength_issues(payload.new_password)
    if issues:
        raise HTTPException(status_code=422, detail=" ".join(issues))
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    record = db.get(PasswordResetToken, user.id) if user else None
    if (record is None or dt.datetime.now(dt.timezone.utc) > record.expires_at
            or not secrets.compare_digest(
                record.token_hash, _hash_token(payload.reset_token.strip()))):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    user.hashed_password = hash_password(payload.new_password)
    db.delete(record)
    db.commit()
    return MessageResponse(message="Password reset successfully.")
