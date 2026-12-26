"""API endpoints for Student Portal, Course Self-Enrollment & Progress Overview (Phase 4)."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_client_user_agent,
    get_current_user,
    get_db,
    require_student_or_higher,
)
from app.models.enrollment import AccessSource
from app.models.user import User
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.enrollment import EnrollmentResponse
from app.services.enrollment import (
    build_enrollment_response,
    check_student_course_enrollment_status,
    enroll_student_in_course,
    list_student_enrollments,
)

router = APIRouter(prefix="/student", tags=["Student Portal & Enrollments"])


@router.post(
    "/enroll/{course_id}",
    response_model=EnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Self-enroll in a course (Free enrollment)",
)
def enroll_course(
    course_id: int,
    request: Request,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> EnrollmentResponse:
    """Self-enroll in a free course.

    - Free enrollment is allowed if course price_bdt == 0 or discount_price_bdt == 0.
    - Idempotent: If already actively enrolled, returns existing record.
    - Paid courses reject direct self-enrollment and require checkout (Phase 7).
    """
    enrollment = enroll_student_in_course(
        db,
        student_id=current_user.id,
        course_id=course_id,
        access_source=AccessSource.FREE_ENROLLMENT,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_enrollment_response(enrollment)


@router.get(
    "/enrollments",
    response_model=PaginatedResponse[EnrollmentResponse],
    status_code=status.HTTP_200_OK,
    summary="List student's active course enrollments with progress",
)
def get_my_enrollments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EnrollmentResponse]:
    """Retrieve all active courses the student is currently enrolled in."""
    enrollments, total = list_student_enrollments(
        db,
        student_id=current_user.id,
        page=page,
        page_size=page_size,
    )
    items = [build_enrollment_response(e) for e in enrollments]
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
    "/courses/{course_id}/status",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Check enrollment status for a specific course",
)
def get_enrollment_status(
    course_id: int,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Check if the current student is enrolled in the given course."""
    return check_student_course_enrollment_status(db, student_id=current_user.id, course_id=course_id)
