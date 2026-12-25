"""SQLAlchemy models for Quizzes, MCQ Questions, Assessment Attempts & Assignments (Phase 5).

Enforces:
- Quizzes with duration, passing percentage, and retake limit controls.
- Questions with optional code snippets and multi-choice options.
- Quiz attempts with timer enforcement, automated score calculation, and result tracking.
- Question-level answers with option selection, review flags, and correct-answer verification.
- Assignments with deadlines, deliverables, and rubric criteria.
- Assignment submissions with version tracking (resubmission support), repo/live URLs, and instructor grading.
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
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.course import ApprovalStatus, Course, CourseSection, PublishStatus


class AssessmentType(str, enum.Enum):
    """Type of academic assessment."""

    QUIZ = "quiz"
    ASSIGNMENT = "assignment"


class AttemptStatus(str, enum.Enum):
    """Lifecycle status of a quiz assessment attempt."""

    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    TIMED_OUT = "timed_out"


class SubmissionStatus(str, enum.Enum):
    """Review and evaluation status for student assignment deliverables."""

    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    GRADED = "graded"
    NEEDS_REVISION = "needs_revision"


# ============================================================================
# Quiz Models
# ============================================================================

class Quiz(Base, TimestampMixin):
    """Course module quiz assessment."""

    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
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
    slug: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    total_marks: Mapped[float] = mapped_column(Numeric(5, 2), default=30.00, nullable=False)
    passing_percentage: Mapped[float] = mapped_column(
        Numeric(5, 2), default=70.00, nullable=False
    )
    max_retakes: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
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
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    section: Mapped["CourseSection | None"] = relationship(
        "CourseSection", foreign_keys=[section_id]
    )
    author: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    questions: Mapped[list["QuizQuestion"]] = relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.sort_order",
    )
    attempts: Mapped[list["QuizAttempt"]] = relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("course_id", "slug", name="uq_course_quiz_slug"),
        Index("ix_quizzes_course_pub", "course_id", "approval_status", "publish_status"),
    )

    def is_visible_to_students(self) -> bool:
        """Only approved and published quizzes are visible to enrolled students."""
        return (
            self.approval_status == ApprovalStatus.APPROVED
            and self.publish_status == PublishStatus.PUBLISHED
            and self.deleted_at is None
        )


class QuizQuestion(Base, TimestampMixin):
    """Individual question inside a quiz assessment."""

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    code_language: Mapped[str | None] = mapped_column(String(50), nullable=True)
    question_type: Mapped[str] = mapped_column(String(50), default="single_choice", nullable=False)
    points: Mapped[float] = mapped_column(Numeric(4, 2), default=2.00, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="questions")
    options: Mapped[list["QuizOption"]] = relationship(
        "QuizOption",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuizOption.option_letter",
    )

    __table_args__ = (
        Index("ix_quiz_question_order", "quiz_id", "sort_order"),
    )


class QuizOption(Base, TimestampMixin):
    """Answer choice for a multiple choice question."""

    __tablename__ = "quiz_options"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("quiz_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    option_letter: Mapped[str] = mapped_column(String(10), nullable=False)  # "A", "B", "C", "D"
    option_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    question: Mapped["QuizQuestion"] = relationship("QuizQuestion", back_populates="options")

    __table_args__ = (
        UniqueConstraint("question_id", "option_letter", name="uq_question_option_letter"),
    )


class QuizAttempt(Base, TimestampMixin):
    """Student examination session / submission record."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    enrollment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("enrollments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[AttemptStatus] = mapped_column(
        Enum(AttemptStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=AttemptStatus.IN_PROGRESS,
        nullable=False,
        index=True,
    )
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    answered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_answers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    marks_obtained: Mapped[float] = mapped_column(Numeric(5, 2), default=0.00, nullable=False)
    total_marks: Mapped[float] = mapped_column(Numeric(5, 2), default=0.00, nullable=False)
    percentage: Mapped[float] = mapped_column(Numeric(5, 2), default=0.00, nullable=False)
    is_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="attempts")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    enrollment: Mapped["Enrollment"] = relationship("Enrollment", foreign_keys=[enrollment_id])
    answers: Mapped[list["QuizAttemptAnswer"]] = relationship(
        "QuizAttemptAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_attempts_student_quiz", "student_id", "quiz_id", "attempt_number"),
    )


class QuizAttemptAnswer(Base, TimestampMixin):
    """Student's recorded response to a specific quiz question."""

    __tablename__ = "quiz_attempt_answers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("quiz_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("quiz_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selected_option_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("quiz_options.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    points_awarded: Mapped[float] = mapped_column(Numeric(4, 2), default=0.00, nullable=False)

    # Relationships
    attempt: Mapped["QuizAttempt"] = relationship("QuizAttempt", back_populates="answers")
    question: Mapped["QuizQuestion"] = relationship("QuizQuestion", foreign_keys=[question_id])
    selected_option: Mapped["QuizOption | None"] = relationship(
        "QuizOption", foreign_keys=[selected_option_id]
    )

    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question_answer"),
    )


# ============================================================================
# Assignment Models
# ============================================================================

class Assignment(Base, TimestampMixin):
    """Course practical project / graded milestone assignment."""

    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="CASCADE"),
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
    slug: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    brief: Mapped[str] = mapped_column(Text, nullable=False)
    deliverables_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    rubric_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    max_marks: Mapped[float] = mapped_column(Numeric(5, 2), default=100.00, nullable=False)
    pass_marks: Mapped[float] = mapped_column(Numeric(5, 2), default=50.00, nullable=False)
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
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    section: Mapped["CourseSection | None"] = relationship(
        "CourseSection", foreign_keys=[section_id]
    )
    author: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    submissions: Mapped[list["AssignmentSubmission"]] = relationship(
        "AssignmentSubmission",
        back_populates="assignment",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("course_id", "slug", name="uq_course_assignment_slug"),
        Index("ix_assignments_course_pub", "course_id", "approval_status", "publish_status"),
    )

    def is_visible_to_students(self) -> bool:
        """Only approved and published assignments are visible to enrolled students."""
        return (
            self.approval_status == ApprovalStatus.APPROVED
            and self.publish_status == PublishStatus.PUBLISHED
            and self.deleted_at is None
        )


class AssignmentSubmission(Base, TimestampMixin):
    """Student practical project submission and instructor evaluation."""

    __tablename__ = "assignment_submissions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    enrollment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("enrollments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    repo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    live_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(SubmissionStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=SubmissionStatus.SUBMITTED,
        nullable=False,
        index=True,
    )
    marks_obtained: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    graded_by: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    # Relationships
    assignment: Mapped["Assignment"] = relationship("Assignment", back_populates="submissions")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    enrollment: Mapped["Enrollment"] = relationship("Enrollment", foreign_keys=[enrollment_id])
    grader: Mapped["User | None"] = relationship("User", foreign_keys=[graded_by])

    __table_args__ = (
        Index("ix_submissions_student_assignment", "student_id", "assignment_id", "version_number"),
    )


# Late import User & Enrollment for type checking
from app.models.enrollment import Enrollment  # noqa: E402
from app.models.user import User  # noqa: E402
