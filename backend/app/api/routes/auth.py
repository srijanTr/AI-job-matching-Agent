"""Authentication routes: register, login, logout, forgot/reset password."""
from __future__ import annotations

import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    create_access_token, hash_password, password_strength_issues, verify_password,
)
from app.database.session import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import (
    ForgotPasswordRequest, LoginRequest, MessageResponse, RegisterRequest,
    ResetPasswordRequest, TokenResponse, UserOut,
)

# Rate limiting guards credential-stuffing / brute-force attempts.
router = APIRouter(
    prefix="/api/auth", tags=["auth"],
    dependencies=[Depends(enforce_auth_rate_limit)],
)

# In-memory store for password-reset tokens (dev/demo flow): email -> (token,
# expiry).  In production this would be a hashed, emailed token.
_RESET_TOKENS: dict[str, tuple[str, float]] = {}
RESET_TOKEN_SECONDS = 15 * 60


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
    if user is None or settings.env == "production":
        # Never reveal whether an email exists, and never hand the token to
        # whoever asks for it once the app is public.
        return MessageResponse(
            message="If an account exists for this email, a reset token has been issued."
        )
    token = secrets.token_urlsafe(24)
    _RESET_TOKENS[user.email] = (token, time.monotonic() + RESET_TOKEN_SECONDS)
    # TODO(production): send the token by email.  Returned here for demo use.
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
    email = payload.email.lower().strip()
    token, expires = _RESET_TOKENS.get(email, ("", 0.0))
    if (not token or time.monotonic() > expires
            or not secrets.compare_digest(token.encode(), payload.reset_token.strip().encode())):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    del _RESET_TOKENS[email]
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return MessageResponse(message="Password reset successfully.")