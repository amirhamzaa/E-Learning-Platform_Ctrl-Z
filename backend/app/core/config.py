<<<<<<< HEAD
"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized, environment-driven backend configuration."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Shikhbe Shobai LMS API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "127.0.0.1"
    PORT: int = Field(default=8000, ge=1, le=65535)

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # MySQL Database (MySQL is the sole approved database engine)
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = Field(default=3306, ge=1, le=65535)
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "shikhbe_shobai_lms"
    MYSQL_CHARSET: str = "utf8mb4"
    DATABASE_URL: str | None = None

    # Connection Pool
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=200)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False

    # Security / JWT (Phase 2)
    JWT_SECRET_KEY: str = "CHANGE_ME_TO_A_STRONG_RANDOM_SECRET"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=1)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1)
    VERIFICATION_CODE_EXPIRE_MINUTES: int = Field(default=15, ge=1)
    PASSWORD_RESET_CODE_EXPIRE_MINUTES: int = Field(default=15, ge=1)

    # Cookie settings for Refresh Token
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    REFRESH_COOKIE_NAME: str = "ss_refresh_token"

    # Email / SMTP Configuration
    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str = "no-reply@shikhbeshobai.com"
    SMTP_FROM_NAME: str = "Shikhbe Shobai LMS"
    SMTP_TLS: bool = True

    # Rate Limiting & Uploads (used in Phase 2+)
    RATE_LIMIT_DEFAULT: str = "120/minute"
    UPLOAD_DIR: str = "uploads"

    # AI Chatbot (Gemini API)
    GEMINI_API_KEY: str | None = None

    @field_validator("API_V1_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")
        return value.rstrip("/")

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_mysql_only_url(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        normalized = value.strip()
        if not normalized.startswith("mysql+pymysql://"):
            raise ValueError(
                "Only MySQL URLs using the 'mysql+pymysql://' scheme are permitted."
            )
        return normalized

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def sqlalchemy_database_uri(self) -> str:
        """Build or return the validated MySQL SQLAlchemy connection URI."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        user = quote_plus(self.MYSQL_USER)
        password = quote_plus(self.MYSQL_PASSWORD)
        credentials = f"{user}:{password}" if self.MYSQL_PASSWORD else user
        return (
            f"mysql+pymysql://{credentials}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
            f"?charset={self.MYSQL_CHARSET}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
=======
"""
Application Core Configuration Module
"""

import json
import os
from typing import List, Optional, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Shikhbe Shobai LMS Auth API"
    API_V1_STR: str = "/api/v1"

    # Database (MySQL only)
    MYSQL_URL: str = "mysql+asyncmy://user:password@localhost/shikhbe_shobai_lms"

    # JWT & Security
    JWT_SECRET_KEY: str = "shikhbe_shobai_secure_development_jwt_secret_key_2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # Email & OTP Settings
    OTP_EXPIRE_MINUTES: int = 10
    OTP_RESEND_COOLDOWN_SECONDS: int = 45
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAILS_FROM_EMAIL: str = "noreply@shikhbeshobai.com"
    EMAILS_FROM_NAME: str = "Shikhbe Shobai LMS"

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://192.168.142.1:3000",
    ]

    # In-memory mock database option (for unit testing)
    USE_MOCK_DB: bool = False

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            v_trimmed = v.strip()
            if v_trimmed.startswith("[") and v_trimmed.endswith("]"):
                try:
                    return json.loads(v_trimmed)
                except Exception:
                    pass
            return [origin.strip() for origin in v_trimmed.split(",") if origin.strip()]
        return v

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
