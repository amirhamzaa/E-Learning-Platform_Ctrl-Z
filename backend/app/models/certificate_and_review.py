"""SQLAlchemy models for Certificates & Course Reviews/Ratings (Phase 8)."""

from datetime import datetime, timezone
import enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


# ============================================================================
# Review Status Enum
# ============================================================================

class ReviewStatus(str, enum.Enum):
    """Moderation status of a student review."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    HIDDEN = "hidden"


# ============================================================================
# 1. Certificate Model
# ============================================================================

class Certificate(Base, TimestampMixin):
    """Verified course completion certificates."""

    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    certificate_number: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False
    )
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
    enrollment_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("enrollments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    student_name: Mapped[str] = mapped_column(String(150), nullable=False)
    course_title: Mapped[str] = mapped_column(String(255), nullable=False)
    issue_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    enrollment: Mapped["Enrollment | None"] = relationship("Enrollment", foreign_keys=[enrollment_id])

    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_cert_student_course"),
        Index("ix_cert_student_course", "student_id", "course_id"),
    )


# ============================================================================
# 2. Course Review Model
# ============================================================================

class CourseReview(Base, TimestampMixin):
    """Student course ratings and written feedback with admin moderation."""

    __tablename__ = "course_reviews"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 to 5 stars
    review_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=ReviewStatus.APPROVED,
        nullable=False,
        index=True,
    )
    moderated_by_admin_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    moderation_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    moderator: Mapped["User | None"] = relationship("User", foreign_keys=[moderated_by_admin_id])

    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_review_student_course"),
        Index("ix_reviews_course_status", "course_id", "status"),
    )


# Late imports for SQLAlchemy type hinting
from app.models.course import Course  # noqa: E402
from app.models.enrollment import Enrollment  # noqa: E402
from app.models.user import User  # noqa: E402
