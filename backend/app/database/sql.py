'''SQLModel based MySQL database layer

Provides:
- Async engine using the MYSQL_URL from settings (mysql+asyncmy)
- Async session dependency for FastAPI
- Declarative SQLModel table models for User and OTPCode
- Helper to create tables on startup (dev mode)
'''

from datetime import datetime
from typing import Optional, AsyncGenerator

from sqlalchemy import Column, Text, text
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine, async_sessionmaker
from sqlmodel import Field, SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

# ---------------------------------------------------------------------------
# Models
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
    phone: Optional[str] = Field(default=None, max_length=40)
    bio: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    institution: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = Field(default=None, max_length=500)
    date_of_birth: Optional[str] = Field(default=None, max_length=40)
    gender: Optional[str] = Field(default=None, max_length=40)
    headline: Optional[str] = Field(default=None, max_length=255)
    linkedin_url: Optional[str] = Field(default=None, max_length=500)
    github_url: Optional[str] = Field(default=None, max_length=500)
    portfolio_url: Optional[str] = Field(default=None, max_length=500)
    facebook_url: Optional[str] = Field(default=None, max_length=500)
    avatar_url: Optional[str] = Field(
        default=None,
        sa_column=Column(Text().with_variant(LONGTEXT, "mysql"), nullable=True),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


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


class Course(SQLModel, table=True):
    __tablename__ = "courses"

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(nullable=False, max_length=255)
    slug: str = Field(nullable=False, unique=True, index=True, max_length=255)
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    category: str = Field(default="Web & Software Dev", nullable=False, max_length=120)
    instructor_name: str = Field(default="Engr. Tanvir Hasan", nullable=False, max_length=120)
    level: str = Field(default="Intermediate", nullable=False, max_length=60)
    price: float = Field(default=0.0, nullable=False)
    is_free: bool = Field(default=False, nullable=False)
    thumbnail_url: str = Field(default="/images/video-learn-screen.jpg", nullable=False, max_length=500)
    is_published: bool = Field(default=True, nullable=False)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class Lesson(SQLModel, table=True):
    __tablename__ = "lessons"

    id: Optional[int] = Field(default=None, primary_key=True)
    course_id: int = Field(foreign_key="courses.id", nullable=False, index=True)
    title: str = Field(nullable=False, max_length=255)
    module_title: str = Field(default="Module 1: Core Lessons", nullable=False, max_length=255)
    order_index: int = Field(default=1, nullable=False)
    duration_label: str = Field(default="15:00", nullable=False, max_length=40)
    video_type: str = Field(default="youtube", nullable=False, max_length=30)  # youtube | gdrive | upload
    video_url: str = Field(nullable=False, max_length=1000)
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Engine & session handling
# Engine is intentionally a module-level singleton so that tests can
# replace it via `app.database.sql.engine = <test_engine>` before import.
# ---------------------------------------------------------------------------

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker] = None


def _get_engine() -> AsyncEngine:
    """Return (and lazily create) the async engine from current settings."""
    global _engine, _session_factory
    if _engine is None:
        from app.core.config import settings
        engine_kwargs = {"echo": False, "future": True}
        if "sqlite" not in settings.MYSQL_URL:
            engine_kwargs.update({"pool_pre_ping": True, "pool_recycle": 300})
        _engine = create_async_engine(settings.MYSQL_URL, **engine_kwargs)
        _session_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    return _engine


def _get_session_factory() -> async_sessionmaker:
    _get_engine()  # ensure initialized
    return _session_factory  # type: ignore[return-value]


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async session."""
    factory = _get_session_factory()
    async with factory() as session:
        yield session


async def create_all_tables() -> None:
    """Create all SQLModel tables. For development; use Alembic in production."""
    from app.core.config import settings
    engine = _get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    if "sqlite" not in settings.MYSQL_URL:
        alter_statements = (
            "ALTER TABLE courses MODIFY COLUMN description TEXT NOT NULL",
            "ALTER TABLE lessons MODIFY COLUMN description TEXT NOT NULL",
            "ALTER TABLE users ADD COLUMN phone VARCHAR(40) NULL",
            "ALTER TABLE users ADD COLUMN bio TEXT NULL",
            "ALTER TABLE users ADD COLUMN institution VARCHAR(255) NULL",
            "ALTER TABLE users ADD COLUMN address VARCHAR(500) NULL",
            "ALTER TABLE users ADD COLUMN date_of_birth VARCHAR(40) NULL",
            "ALTER TABLE users ADD COLUMN gender VARCHAR(40) NULL",
            "ALTER TABLE users ADD COLUMN headline VARCHAR(255) NULL",
            "ALTER TABLE users ADD COLUMN linkedin_url VARCHAR(500) NULL",
            "ALTER TABLE users ADD COLUMN github_url VARCHAR(500) NULL",
            "ALTER TABLE users ADD COLUMN portfolio_url VARCHAR(500) NULL",
            "ALTER TABLE users ADD COLUMN facebook_url VARCHAR(500) NULL",
            "ALTER TABLE users ADD COLUMN avatar_url LONGTEXT NULL",
            "ALTER TABLE users MODIFY COLUMN avatar_url LONGTEXT NULL",
        )
        for ddl in alter_statements:
            try:
                async with engine.begin() as conn:
                    await conn.execute(text(ddl))
            except Exception:
                pass


def override_engine(engine: AsyncEngine) -> None:
    """Replace the engine and session factory (for testing)."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

