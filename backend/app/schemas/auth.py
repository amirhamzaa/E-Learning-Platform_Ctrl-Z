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
        return trimmed

    @field_validator("email")
    @classmethod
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
    created_at: datetime
    updated_at: datetime

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id_to_str(cls, v):
        return str(v) if v is not None else v

    model_config = {
        "from_attributes": True,
    }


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
