"""Instructor course workspace, curriculum builder, and content submission endpoints."""

import re
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_client_user_agent, get_db, require_instructor
from app.models.course import (
    ApprovalStatus,
    Category,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseSection,
    LessonType,
    PublishStatus,
)
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.course import (
    ContentRevisionResponse,
    ContentSubmitRequest,
    CourseDetailResponse,
    CourseResponse,
    LessonCreate,
    LessonReorderRequest,
    LessonResponse,
    LessonUpdate,
    SectionCreate,
    SectionReorderRequest,
    SectionResponse,
    SectionUpdate,
)
from app.services.course import (
    build_course_detail_response,
    build_course_response,
    build_revision_response,
    create_lesson,
    create_section,
    delete_lesson,
    delete_section,
    get_course_by_id,
    list_content_revisions,
    list_instructor_courses,
    reorder_lessons,
    reorder_sections,
    submit_lesson_for_review,
    submit_section_for_review,
    update_lesson,
    update_section,
    verify_instructor_course_access,
)

router = APIRouter(prefix="/instructor", tags=["Instructor Courses & Curriculum"])


# ============================================================================
# Course Workspace
# ============================================================================


class InstructorCourseCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    short_description: str | None = Field(default=None, max_length=1000)
    price_bdt: float = Field(default=0.0, ge=0)
    video_url: str | None = Field(default=None, max_length=500)
    category_id: int | None = Field(default=None)
    duration_label: str | None = Field(default=None, max_length=100)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"{slug or 'course'}-{secrets.token_hex(3)}"


@router.post(
    "/courses",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course (submitted as pending for Admin approval)",
)
def create_instructor_course(
    data: InstructorCourseCreateRequest,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Create a course with optional YouTube/Google Drive video link.

    Starts as pending_review / unpublished until an Admin approves it.
    """
    category = None
    if data.category_id:
        category = db.query(Category).filter(Category.id == data.category_id).first()
    if not category:
        category = db.query(Category).filter(Category.is_active.is_(True)).order_by(Category.id.asc()).first()
    if not category:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active course category found. Please ask an Admin to create one.",
        )

    course = Course(
        category_id=category.id,
        created_by_admin_id=current_instructor.id,
        title=data.title.strip(),
        slug=_slugify(data.title),
        short_description=(data.short_description or "").strip() or None,
        description=(data.short_description or "").strip() or None,
        price_bdt=data.price_bdt,
        duration_label=(data.duration_label or "").strip() or "Self-paced",
        approval_status=ApprovalStatus.PENDING_REVIEW,
        publish_status=PublishStatus.UNPUBLISHED,
    )
    db.add(course)
    db.flush()

    assignment = CourseInstructor(
        course_id=course.id,
        instructor_id=current_instructor.id,
        assigned_by_admin_id=current_instructor.id,
        is_active=True,
    )
    db.add(assignment)

    if data.video_url and data.video_url.strip():
        section = CourseSection(
            course_id=course.id,
            title="Course Content",
            description="Main video lessons",
            sort_order=1,
            approval_status=ApprovalStatus.PENDING_REVIEW,
            publish_status=PublishStatus.UNPUBLISHED,
            created_by=current_instructor.id,
        )
        db.add(section)
        db.flush()

        lesson = CourseLesson(
            course_id=course.id,
            section_id=section.id,
            title=data.title.strip(),
            description=(data.short_description or "").strip() or None,
            lesson_type=LessonType.VIDEO,
            video_url=data.video_url.strip(),
            sort_order=1,
            is_preview=True,
            approval_status=ApprovalStatus.PENDING_REVIEW,
            publish_status=PublishStatus.UNPUBLISHED,
            created_by=current_instructor.id,
        )
        db.add(lesson)

    db.commit()
    db.refresh(course)
    return build_course_response(course)


@router.get(
    "/courses",
    response_model=PaginatedResponse[CourseResponse],
    status_code=status.HTTP_200_OK,
    summary="List courses explicitly assigned to the current instructor",
)
def list_my_assigned_courses(
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CourseResponse]:
    """Retrieve only the courses the calling instructor has been assigned to by an Admin."""
    courses, total = list_instructor_courses(
        db,
        instructor_id=current_instructor.id,
        page=page,
        page_size=page_size,
        search=search,
    )
    items = [build_course_response(c) for c in courses]
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        items=items,
        meta=PaginatedMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        ),
    )


@router.get(
    "/courses/{course_id}",
    response_model=CourseDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full assigned course details and curriculum structure",
)
def get_my_course_details(
    course_id: int,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Retrieve course details. Blocked if instructor is not assigned to this course."""
    verify_instructor_course_access(db, course_id=course_id, user=current_instructor)
    course = get_course_by_id(db, course_id)
    return build_course_detail_response(course)


# ============================================================================
# Curriculum Sections
# ============================================================================

@router.post(
    "/courses/{course_id}/sections",
    response_model=SectionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new section in an assigned course",
)
def create_new_section(
    course_id: int,
    data: SectionCreate,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> SectionResponse:
    """Create a new curriculum section."""
    sec = create_section(
        db,
        course_id=course_id,
        data=data,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return SectionResponse(
        id=sec.id,
        course_id=sec.course_id,
        title=sec.title,
        description=sec.description,
        sort_order=sec.sort_order,
        approval_status=sec.approval_status,
        publish_status=sec.publish_status,
        created_by=sec.created_by,
        lessons_count=0,
        created_at=sec.created_at,
        updated_at=sec.updated_at,
    )


@router.put(
    "/sections/{section_id}",
    response_model=SectionResponse,
    status_code=status.HTTP_200_OK,
    summary="Update section title, description, or ordering",
)
def update_existing_section(
    section_id: int,
    data: SectionUpdate,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> SectionResponse:
    """Update section details."""
    sec = update_section(
        db,
        section_id=section_id,
        data=data,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    lessons_count = len([l for l in sec.lessons if l.deleted_at is None])
    return SectionResponse(
        id=sec.id,
        course_id=sec.course_id,
        title=sec.title,
        description=sec.description,
        sort_order=sec.sort_order,
        approval_status=sec.approval_status,
        publish_status=sec.publish_status,
        created_by=sec.created_by,
        lessons_count=lessons_count,
        created_at=sec.created_at,
        updated_at=sec.updated_at,
    )


@router.delete(
    "/sections/{section_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a curriculum section and its lessons",
)
def delete_existing_section(
    section_id: int,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft-delete section."""
    delete_section(
        db,
        section_id=section_id,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(success=True, message=f"Section {section_id} has been deleted.")


@router.post(
    "/courses/{course_id}/sections/reorder",
    response_model=list[SectionResponse],
    status_code=status.HTTP_200_OK,
    summary="Reorder sections in an assigned course",
)
def reorder_course_sections(
    course_id: int,
    data: SectionReorderRequest,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[SectionResponse]:
    """Batch reorder sections."""
    updated = reorder_sections(
        db,
        course_id=course_id,
        items=data.items,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return [
        SectionResponse(
            id=s.id,
            course_id=s.course_id,
            title=s.title,
            description=s.description,
            sort_order=s.sort_order,
            approval_status=s.approval_status,
            publish_status=s.publish_status,
            created_by=s.created_by,
            lessons_count=len([l for l in s.lessons if l.deleted_at is None]),
            created_at=s.created_at,
            updated_at=s.updated_at,
        )
        for s in updated
    ]


@router.post(
    "/sections/{section_id}/submit",
    response_model=ContentRevisionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit section for admin review",
)
def submit_section(
    section_id: int,
    data: ContentSubmitRequest,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> ContentRevisionResponse:
    """Submit section for review."""
    rev = submit_section_for_review(
        db,
        section_id=section_id,
        user=current_instructor,
        notes=data.notes,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_revision_response(rev)


# ============================================================================
# Curriculum Lessons
# ============================================================================

@router.post(
    "/courses/{course_id}/sections/{section_id}/lessons",
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new lesson inside a section",
)
def create_new_lesson(
    course_id: int,
    section_id: int,
    data: LessonCreate,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> LessonResponse:
    """Create a new lesson."""
    lesson = create_lesson(
        db,
        course_id=course_id,
        section_id=section_id,
        data=data,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return LessonResponse.model_validate(lesson)


@router.put(
    "/lessons/{lesson_id}",
    status_code=status.HTTP_200_OK,
    summary="Update lesson content with version isolation for approved lessons",
)
def update_existing_lesson(
    lesson_id: int,
    data: LessonUpdate,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update lesson content.
    
    CRITICAL WORKFLOW RULE:
    If lesson is already approved & published, the live lesson remains visible to students
    in its current state, and an isolated ContentRevision is queued for Admin approval.
    """
    lesson, revision = update_lesson(
        db,
        lesson_id=lesson_id,
        data=data,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    if revision:
        return {
            "success": True,
            "revision_created": True,
            "message": "Live lesson updated: Edits were isolated in a pending revision and sent to Admin for review. Live lesson remains untouched until approved.",
            "revision": build_revision_response(revision).model_dump(),
            "live_lesson": LessonResponse.model_validate(lesson).model_dump(),
        }

    return {
        "success": True,
        "revision_created": False,
        "message": "Lesson updated successfully.",
        "lesson": LessonResponse.model_validate(lesson).model_dump(),
    }


@router.delete(
    "/lessons/{lesson_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a lesson",
)
def delete_existing_lesson(
    lesson_id: int,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft delete lesson."""
    delete_lesson(
        db,
        lesson_id=lesson_id,
        user=current_instructor,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(success=True, message=f"Lesson {lesson_id} has been deleted.")


@router.post(
    "/sections/{section_id}/lessons/reorder",
    response_model=list[LessonResponse],
    status_code=status.HTTP_200_OK,
    summary="Reorder lessons within a section",
)
def reorder_section_lessons(
    section_id: int,
    course_id: int = Query(..., description="Course ID holding the section"),
    data: LessonReorderRequest = ...,
    request: Request = None,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[LessonResponse]:
    """Batch reorder lessons."""
    updated = reorder_lessons(
        db,
        course_id=course_id,
        section_id=section_id,
        items=data.items,
        user=current_instructor,
        ip_address=get_client_ip(request) if request else None,
        user_agent=get_client_user_agent(request) if request else None,
    )
    return [LessonResponse.model_validate(l) for l in updated]


@router.post(
    "/lessons/{lesson_id}/submit",
    response_model=ContentRevisionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit lesson draft for Admin approval",
)
def submit_lesson(
    lesson_id: int,
    data: ContentSubmitRequest,
    request: Request,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> ContentRevisionResponse:
    """Submit lesson for review."""
    rev = submit_lesson_for_review(
        db,
        lesson_id=lesson_id,
        user=current_instructor,
        notes=data.notes,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_revision_response(rev)


# ============================================================================
# Moderation Submissions Tracking
# ============================================================================

@router.get(
    "/revisions",
    response_model=PaginatedResponse[ContentRevisionResponse],
    status_code=status.HTTP_200_OK,
    summary="List instructor's own submissions with review status and feedback",
)
def list_my_revisions(
    review_status: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ContentRevisionResponse]:
    """Retrieve instructor's submitted revisions with feedback from administration."""
    revisions, total = list_content_revisions(
        db,
        status=review_status,
        submitted_by=current_instructor.id,
        page=page,
        page_size=page_size,
    )
    items = [build_revision_response(r) for r in revisions]
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        items=items,
        meta=PaginatedMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        ),
    )
