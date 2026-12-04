"""Pydantic schemas for user registration, login, and JWT tokens."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class UserRegisterRequest(BaseModel):
    """Registration payload for creating a new platform account."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_and_validate_email(cls, value: str) -> str:
        """Perform lightweight email format validation and lowercase normalization."""
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


class UserLoginRequest(BaseModel):
    """Login payload for obtaining a JWT bearer token."""

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserPublic(BaseModel):
    """Public user representation (never includes password_hash)."""

    id: UUID
    email: str
    full_name: str | None = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token response returned on successful login or registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserPublic
