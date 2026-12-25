"""Admin course, category, instructor assignment, and content review endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_client_user_agent, get_db, require_admin
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.course import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    ContentReviewRequest,
    ContentRevisionResponse,
    CourseCreate,
    CourseDetailResponse,
    CourseInstructorResponse,
    CourseResponse,
    CourseUpdate,
    InstructorAssignRequest,
)
from app.services.course import (
    archive_course,
    assign_instructor_to_course,
    build_course_detail_response,
    build_course_response,
    build_revision_response,
    create_category,
    create_course,
    delete_category,
    delete_course,
    get_category_by_id,
    get_course_by_id,
    list_admin_courses,
    list_categories,
    list_content_revisions,
    publish_course,
    restore_course,
    review_content_submission,
    revoke_instructor_from_course,
    unpublish_course,
    update_category,
    update_course,
)

router = APIRouter(prefix="/admin", tags=["Admin Courses & Curriculum"])


# ============================================================================
# Categories Management (Admin only)
# ============================================================================

@router.get(
    "/categories",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List all categories including inactive ones (Admin only)",
)
def list_all_categories(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """Retrieve all categories with course counts for administrative management."""
    cats = list_categories(db, is_active_only=False)
    return [CategoryResponse.model_validate(c) for c in cats]


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course category (Admin only)",
)
def create_new_category(
    data: CategoryCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Create a new official course category."""
    cat = create_category(db, data=data, admin_id=current_admin.id)
    return CategoryResponse.model_validate(cat)


@router.get(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get category details by ID (Admin only)",
)
def get_category(
    category_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Get category by ID."""
    cat = get_category_by_id(db, category_id)
    return CategoryResponse.model_validate(cat)


@router.put(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Update category details (Admin only)",
)
def update_existing_category(
    category_id: int,
    data: CategoryUpdate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Update category name, description, image, or active status."""
    cat = update_category(db, category_id=category_id, data=data, admin_id=current_admin.id)
    return CategoryResponse.model_validate(cat)


@router.delete(
    "/categories/{category_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete an unused category (Admin only)",
)
def delete_existing_category(
    category_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a category. Rejects deletion if active courses reference it."""
    delete_category(db, category_id=category_id, admin_id=current_admin.id)
    return MessageResponse(success=True, message=f"Category {category_id} was successfully deleted.")


# ============================================================================
# Course Management (Admin only)
# ============================================================================

@router.get(
    "/courses",
    response_model=PaginatedResponse[CourseResponse],
    status_code=status.HTTP_200_OK,
    summary="List all courses with administrative filters and pagination (Admin only)",
)
def list_courses_admin(
    category_id: int | None = Query(None),
    publish_status: str | None = Query(None, description="unpublished, published, archived"),
    approval_status: str | None = Query(None, description="draft, pending_review, approved, rejected"),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CourseResponse]:
    """Retrieve courses with administrative filtering."""
    courses, total = list_admin_courses(
        db,
        page=page,
        page_size=page_size,
        category_id=category_id,
        publish_status=publish_status,
        approval_status=approval_status,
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


@router.post(
    "/courses",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new official course (Admin only)",
)
def create_new_course(
    data: CourseCreate,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Create a new course. Optionally assign instructors directly upon creation."""
    course = create_course(
        db,
        data=data,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


@router.get(
    "/courses/{course_id}",
    response_model=CourseDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get complete course details including curriculum and assigned instructors (Admin only)",
)
def get_course_admin(
    course_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseDetailResponse:
    """Retrieve course with full curriculum sections, lessons, and assigned instructors."""
    course = get_course_by_id(db, course_id)
    return build_course_detail_response(course)


@router.put(
    "/courses/{course_id}",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Update course metadata (Admin only)",
)
def update_existing_course(
    course_id: int,
    data: CourseUpdate,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Update course title, category, pricing, descriptions, learning outcomes, etc."""
    course = update_course(
        db,
        course_id=course_id,
        data=data,
        actor_id=current_admin.id,
        actor_role="admin",
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


@router.delete(
    "/courses/{course_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a course (Admin only)",
)
def delete_existing_course(
    course_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft-delete a course while preserving historical data and audit records."""
    delete_course(
        db,
        course_id=course_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(success=True, message=f"Course {course_id} has been soft-deleted.")


from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.models.course import ApprovalStatus, Course, CourseLesson, CourseSection, LessonType, PublishStatus


class AdminQuickLessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    video_url: str | None = Field(default=None, max_length=500)


@router.post(
    "/courses/{course_id}/lessons",
    status_code=status.HTTP_201_CREATED,
    summary="Add a lesson directly to any course (Admin only)",
)
def add_admin_course_lesson(
    course_id: int,
    data: AdminQuickLessonCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a published lesson directly inside a course (creates default section if missing)."""
    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course with ID {course_id} not found.",
        )

    section = (
        db.query(CourseSection)
        .filter(CourseSection.course_id == course.id, CourseSection.deleted_at.is_(None))
        .order_by(CourseSection.sort_order.asc())
        .first()
    )
    if not section:
        section = CourseSection(
            course_id=course.id,
            title="Course Content",
            description="Main video lessons",
            sort_order=1,
            approval_status=ApprovalStatus.APPROVED,
            publish_status=PublishStatus.PUBLISHED,
            created_by=current_admin.id,
        )
        db.add(section)
        db.flush()

    max_order = (
        db.query(CourseLesson)
        .filter(CourseLesson.section_id == section.id, CourseLesson.deleted_at.is_(None))
        .count()
    )
    lesson = CourseLesson(
        course_id=course.id,
        section_id=section.id,
        title=data.title.strip(),
        description=(data.description or "").strip() or None,
        lesson_type=LessonType.VIDEO,
        video_url=(data.video_url or "").strip() or None,
        sort_order=max_order + 1,
        is_preview=False,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=current_admin.id,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    return {
        "success": True,
        "id": lesson.id,
        "course_id": lesson.course_id,
        "section_id": lesson.section_id,
        "title": lesson.title,
        "video_url": lesson.video_url,
    }


@router.delete(
    "/lessons/{lesson_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete any lesson from any course (Admin only)",
)
def delete_admin_lesson(
    lesson_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft-delete any lesson."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lesson with ID {lesson_id} not found.",
        )

    lesson.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return MessageResponse(success=True, message=f"Lesson {lesson_id} deleted.")


@router.post(
    "/courses/{course_id}/approve",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve and publish a pending instructor course (Admin only)",
)
def approve_and_publish_course(
    course_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Approve course, its sections & lessons, and make it live immediately."""
    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course with ID {course_id} not found.",
        )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    course.approval_status = ApprovalStatus.APPROVED
    course.publish_status = PublishStatus.PUBLISHED
    course.published_at = now

    for section in course.sections:
        if section.deleted_at is None:
            section.approval_status = ApprovalStatus.APPROVED
            section.publish_status = PublishStatus.PUBLISHED

    for lesson in course.lessons:
        if lesson.deleted_at is None:
            lesson.approval_status = ApprovalStatus.APPROVED
            lesson.publish_status = PublishStatus.PUBLISHED

    db.commit()
    db.refresh(course)
    return build_course_response(course)


@router.post(
    "/courses/{course_id}/reject",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject a pending instructor course (Admin only)",
)
def reject_pending_course(
    course_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Mark a course as rejected and keep it unpublished."""
    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course with ID {course_id} not found.",
        )

    course.approval_status = ApprovalStatus.REJECTED
    course.publish_status = PublishStatus.UNPUBLISHED
    db.commit()
    db.refresh(course)
    return build_course_response(course)


@router.post(
    "/courses/{course_id}/publish",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Publish course to public catalog (Admin only - requires >=1 approved section & lesson)",
)
def publish_existing_course(
    course_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Publish a course.
    
    STRICT GATING:
    Requires at least 1 approved section and 1 approved lesson.
    """
    course = publish_course(
        db,
        course_id=course_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


@router.post(
    "/courses/{course_id}/unpublish",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Unpublish course immediately hiding it from students (Admin only)",
)
def unpublish_existing_course(
    course_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Unpublish course."""
    course = unpublish_course(
        db,
        course_id=course_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


@router.post(
    "/courses/{course_id}/archive",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive a course (Admin only)",
)
def archive_existing_course(
    course_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Archive course."""
    course = archive_course(
        db,
        course_id=course_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


@router.post(
    "/courses/{course_id}/restore",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Restore an archived course (Admin only)",
)
def restore_existing_course(
    course_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Restore course from archive to unpublished."""
    course = restore_course(
        db,
        course_id=course_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_course_response(course)


# ============================================================================
# Instructor Assignment Management (Admin only)
# ============================================================================

@router.post(
    "/courses/{course_id}/instructors",
    response_model=CourseInstructorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign an instructor to a course (Admin only)",
)
def assign_instructor(
    course_id: int,
    data: InstructorAssignRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseInstructorResponse:
    """Assign an instructor to a course with specific granular capabilities."""
    assignment = assign_instructor_to_course(
        db,
        course_id=course_id,
        instructor_id=data.instructor_id,
        admin_id=current_admin.id,
        permissions={
            "can_edit_curriculum": data.can_edit_curriculum,
            "can_manage_live_classes": data.can_manage_live_classes,
            "can_upload_recordings": data.can_upload_recordings,
            "can_grade_assessments": data.can_grade_assessments,
            "can_manage_attendance": data.can_manage_attendance,
        },
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    name = (
        assignment.instructor.profile.full_name
        if assignment.instructor and assignment.instructor.profile
        else "Instructor"
    )
    return CourseInstructorResponse(
        id=assignment.id,
        course_id=assignment.course_id,
        instructor_id=assignment.instructor_id,
        instructor_name=name,
        instructor_email=assignment.instructor.email if assignment.instructor else "",
        instructor_code=assignment.instructor.public_code if assignment.instructor else "",
        can_edit_curriculum=assignment.can_edit_curriculum,
        can_manage_live_classes=assignment.can_manage_live_classes,
        can_upload_recordings=assignment.can_upload_recordings,
        can_grade_assessments=assignment.can_grade_assessments,
        can_manage_attendance=assignment.can_manage_attendance,
        is_active=assignment.is_active,
        assigned_at=assignment.assigned_at,
        revoked_at=assignment.revoked_at,
    )


@router.delete(
    "/courses/{course_id}/instructors/{instructor_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke instructor access to course immediately (Admin only)",
)
def revoke_instructor(
    course_id: int,
    instructor_id: int,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke instructor assignment immediately. Content and audit trails are preserved."""
    revoke_instructor_from_course(
        db,
        course_id=course_id,
        instructor_id=instructor_id,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(
        success=True,
        message=f"Instructor {instructor_id} access to course {course_id} has been revoked.",
    )


# ============================================================================
# Content Moderation: Review Queue (Admin only)
# ============================================================================

@router.get(
    "/content-reviews",
    response_model=PaginatedResponse[ContentRevisionResponse],
    status_code=status.HTTP_200_OK,
    summary="List pending content submissions and moderation history (Admin only)",
)
def list_moderation_queue(
    review_status: str | None = Query(None, alias="status", description="pending_review, approved, rejected"),
    entity_type: str | None = Query(None, description="lesson, section"),
    course_id: int | None = Query(None),
    submitted_by: int | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ContentRevisionResponse]:
    """Retrieve moderation queue submissions for admin approval or rejection."""
    revisions, total = list_content_revisions(
        db,
        status=review_status,
        entity_type=entity_type,
        course_id=course_id,
        submitted_by=submitted_by,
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


@router.post(
    "/content-reviews/{revision_id}",
    response_model=ContentRevisionResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve or reject a content submission (Admin only)",
)
def review_submission(
    revision_id: int,
    data: ContentReviewRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ContentRevisionResponse:
    """Review content submission.
    
    If approving: updates underlying section or lesson to APPROVED and PUBLISHED.
    If rejecting: mandatory rejection feedback is enforced.
    """
    rev = review_content_submission(
        db,
        revision_id=revision_id,
        action=data.action,
        feedback=data.feedback,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_revision_response(rev)
