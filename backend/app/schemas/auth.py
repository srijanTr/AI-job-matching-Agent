"""Authentication-related Pydantic schemas."""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints

PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=255)]


class RegisterRequest(BaseModel):
    full_name: PersonName
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=50)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    # Simple reset token flow: server issues a short-lived token via the
    # forgot-password endpoint response (demo) or email (production).
    reset_token: str
    new_password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None = None
    role: str

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    message: str