"""SQLAlchemy models for Live Classes, Attendance Records & Class Recordings (Phase 6).

Enforces:
- Scheduled Google Meet live sessions tied to specific courses and assigned instructors.
- Live class lifecycle: scheduled -> live -> completed / cancelled.
- Class-level and student-level attendance tracking (present, absent, late, excused).
- Class recordings repository with manual upload, duration metadata, and enrollment gating.
- Strict authorization: Only active enrolled students can view links, join classes, and access recordings.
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
from app.models.course import ApprovalStatus, Course, CourseSection, PublishStatus


class ClassStatus(str, enum.Enum):
    """Lifecycle state of a live virtual class."""

    SCHEDULED = "scheduled"
    LIVE = "live"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class AttendanceStatus(str, enum.Enum):
    """Student attendance evaluation status."""

    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    EXCUSED = "excused"


# ============================================================================
# 1. Live Class Model
# ============================================================================

class LiveClass(Base, TimestampMixin):
    """Scheduled live mentor/instructor interactive classroom session."""

    __tablename__ = "live_classes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instructor_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    section_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("course_sections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    scheduled_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    meeting_provider: Mapped[str] = mapped_column(String(50), default="google_meet", nullable=False)
    meeting_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ClassStatus] = mapped_column(
        Enum(ClassStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ClassStatus.SCHEDULED,
        nullable=False,
        index=True,
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    instructor: Mapped["User"] = relationship("User", foreign_keys=[instructor_id])
    section: Mapped["CourseSection | None"] = relationship(
        "CourseSection", foreign_keys=[section_id]
    )
    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship(
        "AttendanceRecord",
        back_populates="live_class",
        cascade="all, delete-orphan",
    )
    recordings: Mapped[list["ClassRecording"]] = relationship(
        "ClassRecording",
        back_populates="live_class",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_live_classes_course_time", "course_id", "scheduled_start_at"),
        Index("ix_live_classes_inst_time", "instructor_id", "scheduled_start_at"),
    )


# ============================================================================
# 2. Attendance Record Model
# ============================================================================

class AttendanceRecord(Base, TimestampMixin):
    """Student attendance entry for a scheduled live class."""

    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    live_class_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("live_classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=AttendanceStatus.PRESENT,
        nullable=False,
        index=True,
    )
    join_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    marked_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    marked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    live_class: Mapped["LiveClass"] = relationship("LiveClass", back_populates="attendance_records")
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    marker: Mapped["User | None"] = relationship("User", foreign_keys=[marked_by])

    __table_args__ = (
        UniqueConstraint("live_class_id", "student_id", name="uq_class_student_attendance"),
        Index("ix_attendance_course_student", "course_id", "student_id"),
    )


# ============================================================================
# 3. Class Recording Model
# ============================================================================

class ClassRecording(Base, TimestampMixin):
    """Archived video recording of a live class session."""

    __tablename__ = "class_recordings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    live_class_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("live_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    section_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("course_sections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_url: Mapped[str] = mapped_column(String(500), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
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
    uploaded_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    live_class: Mapped["LiveClass | None"] = relationship(
        "LiveClass", back_populates="recordings"
    )
    section: Mapped["CourseSection | None"] = relationship(
        "CourseSection", foreign_keys=[section_id]
    )
    uploader: Mapped["User"] = relationship("User", foreign_keys=[uploaded_by])

    __table_args__ = (
        Index("ix_recordings_course_avail", "course_id", "is_available", "publish_status"),
    )

    def is_visible_to_students(self) -> bool:
        """Recording must be approved, published, available, and not deleted."""
        return (
            self.approval_status == ApprovalStatus.APPROVED
            and self.publish_status == PublishStatus.PUBLISHED
            and self.is_available is True
            and self.deleted_at is None
        )


# Late import User for relationships
from app.models.user import User  # noqa: E402
