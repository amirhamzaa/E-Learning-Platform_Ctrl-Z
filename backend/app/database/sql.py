
"""
SQLModel based MySQL database layer

Provides:
- Async engine using the MYSQL_URL from settings
- Async session dependency for FastAPI
- Database models for User, OTPCode, Category and Course
- Helper to create tables on startup (development mode)
"""

from datetime import datetime
from typing import Optional, AsyncGenerator

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncEngine,
    async_sessionmaker,
)

from sqlmodel import Field, SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

# ---------------------------------------------------------------------------
# Import Models
# ---------------------------------------------------------------------------

from app.models.category import Category
from app.models.course import Course


# ---------------------------------------------------------------------------
# User Model
# ---------------------------------------------------------------------------

class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    full_name: str = Field(nullable=False)
    email: str = Field(nullable=False, unique=True, index=True)
    hashed_password: str = Field(nullable=False)
    role: str = Field(default="user", nullable=False)
    is_active: bool = Field(default=True, nullable=False)
    is_verified: bool = Field(default=False, nullable=False)
    email_verified: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------------------
# OTP Code Model
# ---------------------------------------------------------------------------

class OTPCode(SQLModel, table=True):
    __tablename__ = "otp_codes"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(nullable=False, index=True)
    code: str = Field(nullable=False)
    purpose: str = Field(default="email_verification", nullable=False, index=True)
    expires_at: datetime = Field(nullable=False)
    is_used: bool = Field(default=False, nullable=False)
    attempts: int = Field(default=0, nullable=False)
    verified_at: Optional[datetime] = Field(default=None, nullable=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Engine & Session Handling
# ---------------------------------------------------------------------------

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker] = None


def _get_engine() -> AsyncEngine:
    """Return (and lazily create) the async engine from current settings."""

    global _engine, _session_factory

    if _engine is None:
        from app.core.config import settings

        _engine = create_async_engine(
            settings.MYSQL_URL,
            echo=False,
            future=True,
        )

        _session_factory = async_sessionmaker(
            _engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    return _engine


def _get_session_factory() -> async_sessionmaker:
    """Initialize and return the async session factory."""

    _get_engine()

    return _session_factory  # type: ignore[return-value]


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async database session."""

    factory = _get_session_factory()

    async with factory() as session:
        yield session


async def create_all_tables() -> None:
    """Create all registered SQLModel tables."""

    engine = _get_engine()

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)


def override_engine(engine: AsyncEngine) -> None:
    """Replace the engine and session factory for testing."""

    global _engine, _session_factory

    _engine = engine

    _session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
