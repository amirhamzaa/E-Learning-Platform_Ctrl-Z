"""Admin endpoints for Enrollment Management & Access Revocation (Phase 4)."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_client_user_agent,
    get_db,
    require_admin,
)
from app.models.enrollment import EnrollmentStatus
from app.models.user import User
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.enrollment import (
    AdminEnrollmentGrantRequest,
    EnrollmentResponse,
    EnrollmentStatusUpdateRequest,
)
from app.services.enrollment import (
    admin_grant_enrollment,
    admin_update_enrollment_status,
    build_enrollment_response,
    list_admin_enrollments,
)

router = APIRouter(prefix="/admin", tags=["Admin Enrollments & Access Management"])


@router.get(
    "/enrollments",
    response_model=PaginatedResponse[EnrollmentResponse],
    status_code=status.HTTP_200_OK,
    summary="List all student enrollments with filtering (Admin only)",
)
def get_all_enrollments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    course_id: int | None = Query(None),
    student_id: int | None = Query(None),
    status: EnrollmentStatus | None = Query(None),
    search: str | None = Query(None),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EnrollmentResponse]:
    """Retrieve enrollments across courses with administrative filters."""
    enrollments, total = list_admin_enrollments(
        db,
        page=page,
        page_size=page_size,
        course_id=course_id,
        student_id=student_id,
        status=status,
        search=search,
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


@router.post(
    "/enrollments",
    response_model=EnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Manually grant course enrollment to a student (Admin only)",
)
def grant_enrollment(
    data: AdminEnrollmentGrantRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EnrollmentResponse:
    """Admin grants free or sponsored course enrollment to a student."""
    enrollment = admin_grant_enrollment(
        db,
        data=data,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_enrollment_response(enrollment)


@router.patch(
    "/enrollments/{enrollment_id}/status",
    response_model=EnrollmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke or restore student enrollment (Admin only)",
)
def update_enrollment_status(
    enrollment_id: int,
    data: EnrollmentStatusUpdateRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EnrollmentResponse:
    """Revoke or restore access for a student.

    Setting status to 'revoked' immediately terminates classroom video access.
    """
    enrollment = admin_update_enrollment_status(
        db,
        enrollment_id=enrollment_id,
        new_status=data.status,
        reason=data.reason,
        admin_id=current_admin.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return build_enrollment_response(enrollment)
