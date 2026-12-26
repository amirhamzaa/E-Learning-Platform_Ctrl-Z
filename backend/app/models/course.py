"""SQLAlchemy models for Course & Curriculum Management (Phase 3).

Entities:
- Category: Course classification managed by Admin
- Course: Core course entity with metadata, pricing, approval & publish states
- CourseInstructor: Assignment ledger linking courses to instructors
- CourseSection: Curriculum modules / sections
- CourseLesson: Curriculum lessons with video/media references and learning objectives
- ContentRevision: Version history for content edits and Admin approval moderation
"""

from datetime import datetime
import enum
from typing import Any

from sqlalchemy import (
    DECIMAL,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class CourseLevel(str, enum.Enum):
    """Target skill level of the course."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    ALL_LEVELS = "all_levels"


class ApprovalStatus(str, enum.Enum):
    """Content moderation state."""

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class PublishStatus(str, enum.Enum):
    """Visibility state for platform publication."""

    UNPUBLISHED = "unpublished"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class LessonType(str, enum.Enum):
    """Modality of lesson delivery."""

    VIDEO = "video"
    TEXT = "text"
    RESOURCE = "resource"


class Category(Base, TimestampMixin):
    """Admin-managed course taxonomies."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Relationships
    courses: Mapped[list["Course"]] = relationship("Course", back_populates="category")


class Course(Base, TimestampMixin):
    """Core course entity."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_by_admin_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    short_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    level: Mapped[CourseLevel] = mapped_column(
        Enum(CourseLevel, values_callable=lambda obj: [e.value for e in obj]),
        default=CourseLevel.ALL_LEVELS,
        nullable=False,
        index=True,
    )
    language: Mapped[str] = mapped_column(
        String(60), default="Bengali & English Technical Terms", nullable=False
    )
    duration_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    price_bdt: Mapped[float] = mapped_column(
        Numeric(10, 2), default=0.00, nullable=False
    )
    discount_price_bdt: Mapped[float | None] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    learning_outcomes: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    requirements: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    what_you_will_learn: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ApprovalStatus.DRAFT,
        nullable=False,
        index=True,
    )
    publish_status: Mapped[PublishStatus] = mapped_column(
        Enum(PublishStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=PublishStatus.UNPUBLISHED,
        nullable=False,
        index=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True, index=True)

    # Relationships
    category: Mapped["Category"] = relationship("Category", back_populates="courses")
    creator_admin: Mapped["User"] = relationship("User", foreign_keys=[created_by_admin_id])
    instructor_assignments: Mapped[list["CourseInstructor"]] = relationship(
        "CourseInstructor",
        back_populates="course",
        cascade="all, delete-orphan",
    )
    sections: Mapped[list["CourseSection"]] = relationship(
        "CourseSection",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="CourseSection.sort_order",
    )
    lessons: Mapped[list["CourseLesson"]] = relationship(
        "CourseLesson",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="CourseLesson.sort_order",
    )
    revisions: Mapped[list["ContentRevision"]] = relationship(
        "ContentRevision",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="ContentRevision.id.desc()",
    )

    __table_args__ = (
        Index("ix_courses_pub_cat", "publish_status", "category_id"),
        Index("ix_courses_app_pub", "approval_status", "publish_status"),
    )

    def is_visible_to_students(self) -> bool:
        """Only published and non-deleted courses can be viewed by public/students."""
        return self.publish_status == PublishStatus.PUBLISHED and self.deleted_at is None


class CourseInstructor(Base, TimestampMixin):
    """Instructor assignment ledger."""

    __tablename__ = "course_instructors"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instructor_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_by_admin_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    can_edit_curriculum: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_manage_live_classes: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_upload_recordings: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_grade_assessments: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_manage_attendance: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    revoked_by_admin_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    course: Mapped["Course"] = relationship("Course", back_populates="instructor_assignments")
    instructor: Mapped["User"] = relationship("User", foreign_keys=[instructor_id])
    assigned_by_admin: Mapped["User"] = relationship("User", foreign_keys=[assigned_by_admin_id])

    __table_args__ = (
        Index("ix_course_instructor_active", "course_id", "instructor_id", "is_active"),
    )


class CourseSection(Base, TimestampMixin):
    """Curriculum module / section."""

    __tablename__ = "course_sections"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ApprovalStatus.DRAFT,
        nullable=False,
        index=True,
    )
    publish_status: Mapped[PublishStatus] = mapped_column(
        Enum(PublishStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=PublishStatus.UNPUBLISHED,
        nullable=False,
        index=True,
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", back_populates="sections")
    lessons: Mapped[list["CourseLesson"]] = relationship(
        "CourseLesson",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="CourseLesson.sort_order",
    )
    author: Mapped["User"] = relationship("User", foreign_keys=[created_by])

    __table_args__ = (
        Index("ix_sections_course_order", "course_id", "sort_order"),
    )


class CourseLesson(Base, TimestampMixin):
    """Curriculum lesson."""

    __tablename__ = "course_lessons"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    learning_objectives: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    lesson_type: Mapped[LessonType] = mapped_column(
        Enum(LessonType, values_callable=lambda obj: [e.value for e in obj]),
        default=LessonType.VIDEO,
        nullable=False,
    )
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resource_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ApprovalStatus.DRAFT,
        nullable=False,
        index=True,
    )
    publish_status: Mapped[PublishStatus] = mapped_column(
        Enum(PublishStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=PublishStatus.UNPUBLISHED,
        nullable=False,
        index=True,
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", back_populates="lessons")
    section: Mapped["CourseSection"] = relationship("CourseSection", back_populates="lessons")
    author: Mapped["User"] = relationship("User", foreign_keys=[created_by])

    __table_args__ = (
        Index("ix_lessons_section_order", "section_id", "sort_order"),
        Index("ix_lessons_course_visibility", "course_id", "approval_status", "publish_status"),
    )

    def is_visible_to_students(self) -> bool:
        """Only approved and published lessons without soft deletion are visible."""
        return (
            self.approval_status == ApprovalStatus.APPROVED
            and self.publish_status == PublishStatus.PUBLISHED
            and self.deleted_at is None
        )


class ContentRevision(Base, TimestampMixin):
    """Ledger for instructor content submissions, version tracking, and Admin review/moderation."""

    __tablename__ = "content_revisions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ApprovalStatus.PENDING_REVIEW,
        nullable=False,
        index=True,
    )
    submitted_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    review_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", back_populates="revisions")
    author: Mapped["User"] = relationship("User", foreign_keys=[submitted_by])
    reviewer: Mapped["User"] = relationship("User", foreign_keys=[reviewed_by])

    __table_args__ = (
        Index("ix_revisions_entity_version", "entity_type", "entity_id", "version_number"),
        Index("ix_revisions_course_status", "course_id", "status"),
    )


# Late import User for type checking & relationship resolution
from app.models.user import User  # noqa: E402
