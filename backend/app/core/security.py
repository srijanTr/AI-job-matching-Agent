"""Password hashing and JWT token helpers.

Uses bcrypt directly (no passlib version-compatibility issues) and PyJWT
for signed access tokens.  Secrets come from configuration only.
"""
from __future__ import annotations

import datetime as dt

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    """Return a salted bcrypt hash for the given plaintext password."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time verification of a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    """Create a signed JWT containing subject (user id) and role."""
    expire_minutes = expires_minutes or settings.access_token_expire_minutes
    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": str(subject),
        "role": role,
        "iat": now,
        "exp": now + dt.timedelta(minutes=expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT.  Raises ``jwt.PyJWTError`` on failure."""
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])


def password_strength_issues(password: str) -> list[str]:
    """Return a list of human-readable issues; empty list means valid."""
    issues: list[str] = []
    if len(password) < 8:
        issues.append("Password must be at least 8 characters long.")
    if len(password.encode("utf-8")) > 72:  # the most bcrypt can hash
        issues.append("Password must be at most 72 characters long.")
    if not any(c.isalpha() for c in password):
        issues.append("Password must contain at least one letter.")
    if not any(c.isdigit() for c in password):
        issues.append("Password must contain at least one digit.")
    return issues