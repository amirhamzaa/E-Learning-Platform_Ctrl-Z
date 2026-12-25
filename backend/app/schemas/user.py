"""Pydantic schemas for User Profile and User Management."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserProfileResponse(BaseModel):
    """User profile details response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str | None = None
    avatar_path: str | None = None
    headline: str | None = None
    bio: str | None = None
    portfolio_url: str | None = None
    division: str | None = None
    country: str = "Bangladesh"
    updated_at: datetime | None = None


class UserDetailResponse(BaseModel):
    """Complete authenticated user representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    public_code: str
    email: EmailStr
    role: str
    status: str
    email_verified_at: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime
    profile: UserProfileResponse | None = None


class UpdateProfileRequest(BaseModel):
    """Request payload to update current user's own profile."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    headline: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=2000)
    portfolio_url: str | None = Field(default=None, max_length=500)
    division: str | None = Field(default=None, max_length=60)
    country: str | None = Field(default=None, max_length=60)


class UserStatusUpdateRequest(BaseModel):
    """Admin-only account status modification schema."""

    status: str = Field(..., examples=["active", "suspended", "deactivated"])
    reason: str | None = Field(default=None, max_length=500)
