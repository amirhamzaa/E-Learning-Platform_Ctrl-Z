<<<<<<< HEAD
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
=======
"""
Authentication Pydantic Schemas
Defines request validation and response serialization models
"""

import re
from datetime import datetime
from typing import Generic, Optional, TypeVar
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

T = TypeVar("T")


class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="Full legal name")
    email: EmailStr = Field(..., description="Unique email address")
    password: str = Field(..., min_length=8, description="Strong password (min 8 chars, letter & number)")
    confirm_password: Optional[str] = Field(None, description="Password confirmation")

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
        return trimmed

    @field_validator("email")
    @classmethod
<<<<<<< HEAD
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
=======
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number.")
        return v

    @model_validator(mode="after")
    def verify_password_match(self) -> "UserRegister":
        if self.confirm_password is not None:
            if self.password != self.confirm_password:
                raise ValueError("Passwords do not match.")
        return self


class UserLogin(BaseModel):
    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(..., min_length=1, description="Account password")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class UserResponse(BaseModel):
    id: str
    full_name: str
    email: str
    role: str = "user"
    is_active: bool = True
    is_verified: bool = False
    phone: Optional[str] = None
    bio: Optional[str] = None
    institution: Optional[str] = None
    address: Optional[str] = None
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    headline: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    facebook_url: Optional[str] = None
    avatar_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id_to_str(cls, v):
        return str(v) if v is not None else v

    model_config = {
        "from_attributes": True,
    }


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, max_length=40)
    bio: Optional[str] = Field(None, max_length=2000)
    institution: Optional[str] = Field(None, max_length=255)
    address: Optional[str] = Field(None, max_length=500)
    date_of_birth: Optional[str] = Field(None, max_length=40)
    gender: Optional[str] = Field(None, max_length=40)
    headline: Optional[str] = Field(None, max_length=255)
    linkedin_url: Optional[str] = Field(None, max_length=500)
    github_url: Optional[str] = Field(None, max_length=500)
    portfolio_url: Optional[str] = Field(None, max_length=500)
    facebook_url: Optional[str] = Field(None, max_length=500)
    avatar_url: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("New password must be at least 8 characters and include a letter and a number.")
        return v

    @model_validator(mode="after")
    def check_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirmation do not match.")
        return self


class SendOtpRequest(BaseModel):
    email: EmailStr = Field(..., description="Target email address")
    purpose: str = Field(default="email_verification", description="OTP purpose (e.g. email_verification, password_reset)")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class VerifyOtpRequest(BaseModel):
    email: EmailStr = Field(..., description="Registered email address")
    otp_code: str = Field(..., min_length=6, max_length=6, description="6-digit verification code")
    purpose: str = Field(default="email_verification", description="OTP purpose")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("otp_code")
    @classmethod
    def validate_code_format(cls, v: str) -> str:
        cleaned = re.sub(r"\D", "", v)
        if len(cleaned) != 6:
            raise ValueError("OTP code must consist of exactly 6 numeric digits.")
        return cleaned


class ResendOtpRequest(BaseModel):
    email: EmailStr = Field(..., description="Registered email address")
    purpose: str = Field(default="email_verification", description="OTP purpose")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class OtpVerificationResponse(BaseModel):
    is_verified: bool = True
    email: str
    access_token: Optional[str] = None
    token_type: Optional[str] = "bearer"
    user: Optional[UserResponse] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class StandardResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str
    data: Optional[T] = None
    error: Optional[str] = None
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
