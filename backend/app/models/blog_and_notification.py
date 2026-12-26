"""SQLAlchemy models for Blog/CMS, Notifications & Platform Settings (Phase 9)."""

from datetime import datetime
import enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


# ============================================================================
# Enums
# ============================================================================

class BlogPostStatus(str, enum.Enum):
    """Publishing state of a blog post."""

    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class NotificationType(str, enum.Enum):
    """Types of system and interactive notifications."""

    ENROLLMENT_CONFIRMED = "enrollment_confirmed"
    PAYMENT_SUCCESS = "payment_success"
    LIVE_CLASS_REMINDER = "live_class_reminder"
    ASSIGNMENT_GRADED = "assignment_graded"
    QUIZ_SCORED = "quiz_scored"
    CERTIFICATE_ISSUED = "certificate_issued"
    REFUND_UPDATE = "refund_update"
    SYSTEM_ANNOUNCEMENT = "system_announcement"


# ============================================================================
# 1. Blog Category Model
# ============================================================================

class BlogCategory(Base, TimestampMixin):
    """Topic classifications for articles and news."""

    __tablename__ = "blog_categories"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    posts: Mapped[list["BlogPost"]] = relationship(
        "BlogPost",
        back_populates="category",
        cascade="all, delete-orphan",
    )


# ============================================================================
# 2. Blog Post Model
# ============================================================================

class BlogPost(Base, TimestampMixin):
    """Published articles, career guides, and developer stories."""

    __tablename__ = "blog_posts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("blog_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    cover_image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_caption: Mapped[str | None] = mapped_column(String(255), nullable=True)
    read_time_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    claps_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[BlogPostStatus] = mapped_column(
        Enum(BlogPostStatus, name="blog_post_status"),
        default=BlogPostStatus.DRAFT,
        nullable=False,
        index=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    # Relationships
    category: Mapped["BlogCategory"] = relationship("BlogCategory", back_populates="posts")
    author: Mapped["User"] = relationship("User", foreign_keys=[author_id])

    __table_args__ = (
        Index("idx_blog_post_status_pub", "status", "published_at"),
    )


# ============================================================================
# 3. Notification Model
# ============================================================================

class Notification(Base):
    """User in-app notifications and alerts."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"),
        nullable=False,
        index=True,
    )
    action_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        Index("idx_notifications_user_read", "user_id", "is_read", "created_at"),
    )


# ============================================================================
# 4. System Setting Model
# ============================================================================

class SystemSetting(Base, TimestampMixin):
    """Platform configuration key-value storage."""

    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by_admin_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    updated_by_admin: Mapped["User"] = relationship("User", foreign_keys=[updated_by_admin_id])
