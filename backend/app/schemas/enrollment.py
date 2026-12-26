"""Pydantic schemas for Student Enrollment & Video Learning Progress (Phase 4)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.course import LessonType
from app.models.enrollment import AccessSource, EnrollmentStatus


# ============================================================================
# Enrollment Schemas
# ============================================================================

class EnrollmentCreateRequest(BaseModel):
    """Student requests enrollment in a course."""

    course_id: int = Field(..., examples=[1])


class AdminEnrollmentGrantRequest(BaseModel):
    """Admin manually grants enrollment to a student."""

    student_id: int = Field(..., examples=[3])
    course_id: int = Field(..., examples=[1])
    access_source: AccessSource = Field(default=AccessSource.ADMIN_GRANT)
    status: EnrollmentStatus = Field(default=EnrollmentStatus.ACTIVE)


class EnrollmentStatusUpdateRequest(BaseModel):
    """Admin updates enrollment status (active, revoked, refunded)."""

    status: EnrollmentStatus = Field(..., examples=["revoked"])
    reason: str | None = Field(default=None, examples=["Student requested cancellation"])


class EnrollmentResponse(BaseModel):
    """Complete enrollment details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    student_code: str | None = None
    course_id: int
    course_title: str
    course_slug: str
    course_thumbnail: str | None = None
    access_source: AccessSource
    status: EnrollmentStatus
    progress_percent: float
    last_lesson_id: int | None = None
    last_lesson_title: str | None = None
    enrolled_at: datetime
    completed_at: datetime | None = None


# ============================================================================
# Video Learning & Progress Schemas
# ============================================================================

class ProgressUpdateRequest(BaseModel):
    """Heartbeat or seek progress update."""

    lesson_id: int = Field(..., examples=[1])
    watched_seconds: int = Field(..., ge=0, examples=[125])


class LessonCompletionToggleRequest(BaseModel):
    """Explicitly mark lesson completed or incomplete."""

    is_completed: bool = Field(default=True)


class LessonProgressResponse(BaseModel):
    """Progress record for a specific lesson."""

    model_config = ConfigDict(from_attributes=True)

    lesson_id: int
    watched_seconds: int
    is_completed: bool
    completed_at: datetime | None = None
    last_watched_at: datetime


class LessonMaterialResponse(BaseModel):
    """Downloadable resource attached to a lesson."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lesson_id: int
    title: str
    file_path: str
    mime_type: str | None = None
    file_size_bytes: int | None = None


class LessonMaterialCreateRequest(BaseModel):
    """Instructor uploads or attaches material to lesson."""

    title: str = Field(..., min_length=2, max_length=255)
    file_path: str = Field(..., max_length=500)
    mime_type: str | None = Field(default=None, max_length=100)
    file_size_bytes: int | None = Field(default=None, ge=0)


class ClassroomLessonItem(BaseModel):
    """Lesson view for enrolled student with video streaming details and progress."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str | None = None
    description: str | None = None
    learning_objectives: list[str] | None = None
    lesson_type: LessonType
    video_url: str | None = None
    video_duration_seconds: int = 0
    is_preview: bool
    sort_order: int
    watched_seconds: int = 0
    is_completed: bool = False
    completed_at: datetime | None = None
    materials: list[LessonMaterialResponse] = []


class ClassroomSectionItem(BaseModel):
    """Section container for classroom syllabus."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    sort_order: int
    lessons: list[ClassroomLessonItem] = []


class ClassroomResponse(BaseModel):
    """Full classroom curriculum & playback state returned to enrolled students."""

    model_config = ConfigDict(from_attributes=True)

    course_id: int
    course_title: str
    course_slug: str
    course_thumbnail: str | None = None
    enrollment_id: int
    enrollment_status: EnrollmentStatus
    progress_percent: float
    last_lesson_id: int | None = None
    total_lessons: int
    completed_lessons: int
    sections: list[ClassroomSectionItem] = []
