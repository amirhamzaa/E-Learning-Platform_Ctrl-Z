<<<<<<< HEAD
"""Pydantic schemas for Course & Curriculum Management (Phase 3)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.course import ApprovalStatus, CourseLevel, LessonType, PublishStatus


# ============================================================================
# Category Schemas
# ============================================================================

class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Web Development"])
    slug: str | None = Field(default=None, max_length=100, examples=["web-development"])
    description: str | None = Field(default=None, examples=["Full-stack engineering and web design"])
    image_path: str | None = Field(default=None, max_length=500)
    is_active: bool = Field(default=True)


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    slug: str | None = Field(default=None, max_length=100)
    description: str | None = None
    image_path: str | None = None
    is_active: bool | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None = None
    image_path: str | None = None
    is_active: bool
    courses_count: int = 0
    created_at: datetime
    updated_at: datetime


# ============================================================================
# Instructor Assignment Schemas
# ============================================================================

class InstructorAssignRequest(BaseModel):
    instructor_id: int = Field(..., examples=[2])
    can_edit_curriculum: bool = Field(default=True)
    can_manage_live_classes: bool = Field(default=True)
    can_upload_recordings: bool = Field(default=True)
    can_grade_assessments: bool = Field(default=True)
    can_manage_attendance: bool = Field(default=True)


class CourseInstructorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    instructor_id: int
    instructor_name: str
    instructor_email: str
    instructor_code: str
    can_edit_curriculum: bool
    can_manage_live_classes: bool
    can_upload_recordings: bool
    can_grade_assessments: bool
    can_manage_attendance: bool
    is_active: bool
    assigned_at: datetime
    revoked_at: datetime | None = None


# ============================================================================
# Course Schemas
# ============================================================================

class CourseBase(BaseModel):
    category_id: int = Field(..., examples=[1])
    title: str = Field(..., min_length=3, max_length=255, examples=["Full-Stack MERN Mastery"])
    slug: str | None = Field(default=None, max_length=255, examples=["full-stack-mern-mastery"])
    short_description: str | None = Field(default=None, examples=["Comprehensive full stack web development"])
    description: str | None = Field(default=None)
    thumbnail_path: str | None = Field(default=None, max_length=500)
    level: CourseLevel = Field(default=CourseLevel.ALL_LEVELS)
    language: str = Field(default="Bengali & English Technical Terms", max_length=60)
    duration_label: str | None = Field(default=None, max_length=100, examples=["24 Weeks"])
    price_bdt: float = Field(default=0.00, ge=0.0)
    discount_price_bdt: float | None = Field(default=None, ge=0.0)
    learning_outcomes: list[str] | None = None
    requirements: list[str] | None = None
    what_you_will_learn: list[str] | None = None


class CourseCreate(CourseBase):
    assigned_instructor_ids: list[int] | None = Field(default=None, examples=[[2]])


class CourseUpdate(BaseModel):
    category_id: int | None = None
    title: str | None = Field(default=None, min_length=3, max_length=255)
    slug: str | None = Field(default=None, max_length=255)
    short_description: str | None = None
    description: str | None = None
    thumbnail_path: str | None = None
    level: CourseLevel | None = None
    language: str | None = None
    duration_label: str | None = None
    price_bdt: float | None = Field(default=None, ge=0.0)
    discount_price_bdt: float | None = Field(default=None, ge=0.0)
    learning_outcomes: list[str] | None = None
    requirements: list[str] | None = None
    what_you_will_learn: list[str] | None = None


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    category_name: str | None = None
    created_by_admin_id: int
    title: str
    slug: str
    short_description: str | None = None
    description: str | None = None
    thumbnail_path: str | None = None
    level: CourseLevel
    language: str
    duration_label: str | None = None
    price_bdt: float
    discount_price_bdt: float | None = None
    learning_outcomes: list[str] | None = None
    requirements: list[str] | None = None
    what_you_will_learn: list[str] | None = None
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    published_at: datetime | None = None
    sections_count: int = 0
    lessons_count: int = 0
    assigned_instructors: list[CourseInstructorResponse] = []
    created_at: datetime
    updated_at: datetime


# ============================================================================
# Section Schemas
# ============================================================================

class SectionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255, examples=["Module 1: React 19 Core"])
    description: str | None = Field(default=None)
    sort_order: int = Field(default=1, ge=1)


class SectionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    sort_order: int | None = Field(default=None, ge=1)


class SectionReorderItem(BaseModel):
    section_id: int
    sort_order: int = Field(..., ge=1)


class SectionReorderRequest(BaseModel):
    items: list[SectionReorderItem]


class SectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    title: str
    description: str | None = None
    sort_order: int
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    created_by: int
    lessons_count: int = 0
    created_at: datetime
    updated_at: datetime


# ============================================================================
# Lesson Schemas
# ============================================================================

class LessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255, examples=["Component Lifecycle & Hooks"])
    slug: str | None = Field(default=None, max_length=255)
    description: str | None = None
    learning_objectives: list[str] | None = None
    lesson_type: LessonType = Field(default=LessonType.VIDEO)
    video_url: str | None = Field(default=None, max_length=500)
    video_duration_seconds: int = Field(default=0, ge=0)
    resource_metadata: dict[str, Any] | None = None
    is_preview: bool = Field(default=False)
    sort_order: int = Field(default=1, ge=1)


class LessonUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    slug: str | None = None
    description: str | None = None
    learning_objectives: list[str] | None = None
    lesson_type: LessonType | None = None
    video_url: str | None = None
    video_duration_seconds: int | None = Field(default=None, ge=0)
    resource_metadata: dict[str, Any] | None = None
    is_preview: bool | None = None
    sort_order: int | None = Field(default=None, ge=1)


class LessonReorderItem(BaseModel):
    lesson_id: int
    sort_order: int = Field(..., ge=1)


class LessonReorderRequest(BaseModel):
    items: list[LessonReorderItem]


class LessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    section_id: int
    title: str
    slug: str | None = None
    description: str | None = None
    learning_objectives: list[str] | None = None
    lesson_type: LessonType
    video_url: str | None = None
    video_duration_seconds: int = 0
    resource_metadata: dict[str, Any] | None = None
    is_preview: bool
    sort_order: int
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    created_by: int
    created_at: datetime
    updated_at: datetime


class SectionDetailResponse(SectionResponse):
    lessons: list[LessonResponse] = []


class CourseDetailResponse(CourseResponse):
    sections: list[SectionDetailResponse] = []


# ============================================================================
# Content Revision & Approval Schemas
# ============================================================================

class ContentSubmitRequest(BaseModel):
    notes: str | None = Field(default=None, examples=["Curriculum outline complete and ready for review."])


class ContentReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$", examples=["approve", "reject"])
    feedback: str | None = Field(default=None, examples=["Please update lesson 2 description with prerequisites."])

    @model_validator(mode="after")
    def validate_rejection_feedback(self) -> "ContentReviewRequest":
        if self.action == "reject" and (not self.feedback or len(self.feedback.strip()) < 5):
            raise ValueError("Mandatory rejection feedback (at least 5 characters) is required when rejecting content.")
        return self


class ContentRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_title: str | None = None
    entity_type: str
    entity_id: int
    version_number: int
    title: str
    payload_json: dict[str, Any]
    status: ApprovalStatus
    submitted_by: int
    submitted_by_name: str | None = None
    submitted_at: datetime
    reviewed_by: int | None = None
    reviewed_by_name: str | None = None
    reviewed_at: datetime | None = None
    review_feedback: str | None = None
    published_at: datetime | None = None
    created_at: datetime


# ============================================================================
# Public Student Catalog Schemas
# ============================================================================

class PublicLessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str | None = None
    description: str | None = None
    learning_objectives: list[str] | None = None
    lesson_type: LessonType
    video_url: str | None = None  # Exposed only if is_preview is True
    video_duration_seconds: int = 0
    is_preview: bool
    sort_order: int


class PublicSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    sort_order: int
    lessons: list[PublicLessonResponse] = []


class PublicCourseListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str
    short_description: str | None = None
    category_name: str | None = None
    thumbnail_path: str | None = None
    level: CourseLevel
    language: str
    duration_label: str | None = None
    price_bdt: float
    discount_price_bdt: float | None = None
    instructor_names: list[str] = []
    total_lessons_count: int = 0


class PublicCourseDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str
    short_description: str | None = None
    description: str | None = None
    category_name: str | None = None
    thumbnail_path: str | None = None
    level: CourseLevel
    language: str
    duration_label: str | None = None
    price_bdt: float
    discount_price_bdt: float | None = None
    learning_outcomes: list[str] | None = None
    requirements: list[str] | None = None
    what_you_will_learn: list[str] | None = None
    instructors: list[dict[str, Any]] = []
    sections: list[PublicSectionResponse] = []
    total_sections: int = 0
    total_lessons: int = 0
=======
"""Course & Lesson Pydantic Schemas"""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


VideoSourceType = Literal["youtube", "gdrive", "upload"]


class LessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    module_title: str = Field(default="Module 1: Core Lessons", max_length=255)
    order_index: int = Field(default=1, ge=1)
    duration_label: str = Field(default="15:00", max_length=40)
    video_type: VideoSourceType = Field(default="youtube")
    video_url: str = Field(..., min_length=3, max_length=1000)
    description: str = Field(default="", max_length=2000)


class LessonResponse(BaseModel):
    id: int
    course_id: int
    title: str
    module_title: str
    order_index: int
    duration_label: str
    video_type: str
    video_url: str
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CourseCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(default="", max_length=5000)
    category: str = Field(default="Web & Software Dev", max_length=120)
    instructor_name: str = Field(default="Engr. Tanvir Hasan", max_length=120)
    level: str = Field(default="Intermediate", max_length=60)
    price: float = Field(default=0.0, ge=0.0)
    is_free: bool = Field(default=False)
    thumbnail_url: str = Field(default="/images/video-learn-screen.jpg", max_length=500)
    is_published: bool = Field(default=True)
    lessons: List[LessonCreate] = Field(default_factory=list)


class CourseResponse(BaseModel):
    id: int
    title: str
    slug: str
    description: str
    category: str
    instructor_name: str
    level: str
    price: float
    is_free: bool
    thumbnail_url: str
    is_published: bool
    created_at: datetime
    lessons: List[LessonResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
