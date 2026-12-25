"""SQLAlchemy models for Student Enrollment & Video Learning Progress (Phase 4).

Enforces:
- Normalized enrollment state (student_id + course_id unique constraint)
- Progress tracking per lesson (watched seconds, completion timestamp)
- Downloadable lesson materials with access control
- Foreign key cascading and referential integrity
"""

from datetime import datetime, timezone
import enum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.course import ApprovalStatus, Course, CourseLesson, PublishStatus


class AccessSource(str, enum.Enum):
    """Source of course enrollment."""

    PAYMENT = "payment"
    ADMIN_GRANT = "admin_grant"
    FREE_ENROLLMENT = "free_enrollment"


class EnrollmentStatus(str, enum.Enum):
    """Lifecycle status of a student course enrollment."""

    ACTIVE = "active"
    REVOKED = "revoked"
    COMPLETED = "completed"
    REFUNDED = "refunded"


class Enrollment(Base, TimestampMixin):
    """Student course enrollment record."""

    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    access_source: Mapped[AccessSource] = mapped_column(
        Enum(AccessSource, values_callable=lambda obj: [e.value for e in obj]),
        default=AccessSource.FREE_ENROLLMENT,
        nullable=False,
        index=True,
    )
    status: Mapped[EnrollmentStatus] = mapped_column(
        Enum(EnrollmentStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=EnrollmentStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    progress_percent: Mapped[float] = mapped_column(
        Numeric(5, 2), default=0.00, nullable=False
    )
    last_lesson_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("course_lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )

    # Relationships
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    last_lesson: Mapped["CourseLesson | None"] = relationship(
        "CourseLesson", foreign_keys=[last_lesson_id]
    )
    lesson_progress_records: Mapped[list["LessonProgress"]] = relationship(
        "LessonProgress",
        back_populates="enrollment",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_student_course_enrollment"),
        Index("ix_enrollments_student_status", "student_id", "status"),
        Index("ix_enrollments_course_status", "course_id", "status"),
    )

    def is_active(self) -> bool:
        """Check if enrollment currently grants access to course learning content."""
        return self.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED)


class LessonProgress(Base, TimestampMixin):
    """Granular video playback and completion tracking for an enrolled student."""

    __tablename__ = "lesson_progress"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("enrollments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    watched_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_completed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    last_watched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    # Relationships
    enrollment: Mapped["Enrollment"] = relationship(
        "Enrollment", back_populates="lesson_progress_records"
    )
    lesson: Mapped["CourseLesson"] = relationship(
        "CourseLesson", foreign_keys=[lesson_id]
    )

    __table_args__ = (
        UniqueConstraint("enrollment_id", "lesson_id", name="uq_enrollment_lesson_progress"),
        Index("ix_lesson_progress_enrollment_comp", "enrollment_id", "is_completed"),
    )


class LessonMaterial(Base, TimestampMixin):
    """Downloadable resources, source files, and lecture attachments for a lesson."""

    __tablename__ = "lesson_materials"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    lesson_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("course_lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ApprovalStatus.APPROVED,
        nullable=False,
        index=True,
    )
    publish_status: Mapped[PublishStatus] = mapped_column(
        Enum(PublishStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=PublishStatus.PUBLISHED,
        nullable=False,
        index=True,
    )
    uploaded_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Relationships
    lesson: Mapped["CourseLesson"] = relationship(
        "CourseLesson", foreign_keys=[lesson_id]
    )
    uploader: Mapped["User"] = relationship("User", foreign_keys=[uploaded_by])

    __table_args__ = (
        Index("ix_materials_lesson_pub", "lesson_id", "approval_status", "publish_status"),
    )


# Late import User for relationship resolution
from app.models.user import User  # noqa: E402
