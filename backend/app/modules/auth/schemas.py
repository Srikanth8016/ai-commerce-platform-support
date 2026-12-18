"""Pydantic v2 request and response schemas for authentication and profiles."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.auth.security import validate_password_strength


class RegisterRequest(BaseModel):
    """Customer registration payload (roles cannot be supplied by clients)."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(examples=["customer@example.com"])
    password: str = Field(
        min_length=10,
        max_length=128,
        examples=["Str0ng!Pass#2026"],
    )
    first_name: str = Field(min_length=1, max_length=100, examples=["Asha"])
    last_name: str = Field(min_length=1, max_length=100, examples=["Patel"])
    phone_number: str | None = Field(default=None, max_length=32, examples=["+14155550199"])

    @field_validator("password")
    @classmethod
    def _check_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginRequest(BaseModel):
    """Email and password login credentials."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(examples=["customer@example.com"])
    password: str = Field(min_length=1, max_length=128, examples=["Str0ng!Pass#2026"])


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation request."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    """Logout request revoking the supplied refresh token."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=16, max_length=512)


class UpdateProfileRequest(BaseModel):
    """Permitted profile update fields for authenticated users."""

    model_config = ConfigDict(extra="forbid")

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone_number: str | None = Field(default=None, max_length=32)


class ChangePasswordRequest(BaseModel):
    """In-session password change payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _check_new_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class DeleteAccountRequest(BaseModel):
    """Self-service account deactivation/anonymization confirmation."""

    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=128)


class TokenPairResponse(BaseModel):
    """JWT access token and rotated opaque refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")


class UserProfileResponse(BaseModel):
    """Public user profile representation (never includes password_hash)."""

    id: uuid.UUID
    email: EmailStr
    first_name: str
    last_name: str
    phone_number: str | None
    is_active: bool
    is_verified: bool
    roles: list[str]
    permissions: list[str]
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    """Generic status message response."""

    message: str


class RoleAccessTestResponse(BaseModel):
    """Response for role-protected verification endpoints."""

    message: str
    user_id: uuid.UUID
    roles: list[str]
