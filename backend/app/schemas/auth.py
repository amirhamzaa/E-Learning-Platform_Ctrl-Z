"""Pydantic schemas for authentication and authorization workflows."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import validate_password_strength


class RegisterRequest(BaseModel):
    """Student registration input schema."""

    full_name: str = Field(..., min_length=2, max_length=150, examples=["Ariful Islam"])
    email: EmailStr = Field(..., examples=["student@shikhbeshobai.com"])
    phone: str | None = Field(default=None, max_length=30, examples=["01712345678"])
    division: str | None = Field(default=None, max_length=60, examples=["Dhaka"])
    password: str = Field(..., min_length=8, max_length=128, examples=["Pass@123456!"])
    confirm_password: str | None = Field(default=None, min_length=8, max_length=128, examples=["Pass@123456!"])
    terms_consent: bool = Field(default=True, examples=[True])

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 2:
            raise ValueError("Full legal name must be at least 2 characters long.")
        return trimmed

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        is_strong, err_msg = validate_password_strength(value)
        if not is_strong:
            raise ValueError(err_msg)
        return value

    @model_validator(mode="after")
    def verify_password_match(self) -> "RegisterRequest":
        if self.confirm_password is not None and self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        if not self.terms_consent:
            raise ValueError("You must agree to the Terms of Service to register.")
        return self


class LoginRequest(BaseModel):
    """Email and password login schema."""

    email: str = Field(..., examples=["student@shikhbeshobai.com"])
    password: str = Field(..., min_length=1, max_length=128, examples=["Pass@123456!"])

    @field_validator("email")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().lower()


class UserBriefResponse(BaseModel):
    """Basic user details embedded inside authentication responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    public_code: str
    email: str
    role: str
    status: str
    full_name: str
    avatar_path: str | None = None
    email_verified: bool


class TokenResponse(BaseModel):
    """JWT Access and Refresh token response payload."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserBriefResponse


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation request."""

    refresh_token: str | None = Field(default=None, examples=["base64_refresh_token_string"])


class VerifyEmailRequest(BaseModel):
    """6-digit numeric OTP email verification schema."""

    email: EmailStr = Field(..., examples=["student@shikhbeshobai.com"])
    code: str = Field(..., min_length=4, max_length=10, examples=["123456"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip()


class ResendVerificationRequest(BaseModel):
    """Resend email verification request."""

    email: EmailStr = Field(..., examples=["student@shikhbeshobai.com"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ForgotPasswordRequest(BaseModel):
    """Forgot password request."""

    email: EmailStr = Field(..., examples=["student@shikhbeshobai.com"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    """Password reset using code/token schema."""

    email: EmailStr = Field(..., examples=["student@shikhbeshobai.com"])
    code: str = Field(..., min_length=4, max_length=128, examples=["123456"])
    new_password: str = Field(..., min_length=8, max_length=128, examples=["NewPass@123456!"])
    confirm_password: str = Field(..., min_length=8, max_length=128, examples=["NewPass@123456!"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip()

    @field_validator("new_password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        is_strong, err_msg = validate_password_strength(value)
        if not is_strong:
            raise ValueError(err_msg)
        return value

    @model_validator(mode="after")
    def verify_password_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New passwords do not match.")
        return self


class ChangePasswordRequest(BaseModel):
    """Authenticated password change schema."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        is_strong, err_msg = validate_password_strength(value)
        if not is_strong:
            raise ValueError(err_msg)
        return value

    @model_validator(mode="after")
    def verify_password_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New passwords do not match.")
        if self.current_password == self.new_password:
            raise ValueError("New password must be different from current password.")
        return self


class MessageResponse(BaseModel):
    """Simple confirmation response schema."""

    success: bool = True
    message: str
    detail: Any = None
