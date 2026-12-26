"""API endpoints for Admin Certificate Management & Review Moderation (Phase 8)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.api.v1.endpoints.certificates import serialize_certificate
from app.api.v1.endpoints.course_reviews import serialize_review
from app.models.certificate_and_review import ReviewStatus
from app.models.user import User
from app.schemas.certificate_and_review import (
    AdminCertificateIssueRequest,
    AdminCertificateRevokeRequest,
    AdminReviewModerateRequest,
    CertificateListResponse,
    CertificateResponse,
    CourseReviewListResponse,
    CourseReviewResponse,
)
from app.schemas.common import MessageResponse
from app.services.certificate_and_review import CertificateService, CourseReviewService

router = APIRouter(prefix="/admin", tags=["Admin - Certificates & Reviews"])


# ============================================================================
# Admin Certificate Endpoints
# ============================================================================

@router.get(
    "/certificates",
    response_model=CertificateListResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: List, search, and audit all certificates",
)
def admin_list_certificates(
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CertificateListResponse:
    """View all issued and revoked certificates across students and courses."""
    items, total = CertificateService.list_admin_certificates(
        db, search=search, page=page, per_page=per_page
    )
    return CertificateListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_certificate(c) for c in items],
    )


@router.post(
    "/certificates/issue",
    response_model=CertificateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin: Manually grant/issue a certificate to a student",
)
def admin_issue_certificate(
    req: AdminCertificateIssueRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CertificateResponse:
    """Manually issue certificate to any student."""
    cert = CertificateService.issue_admin_certificate(db, admin_user=current_admin, req=req)
    return serialize_certificate(cert)


@router.post(
    "/certificates/{certificate_id}/revoke",
    response_model=CertificateResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: Revoke an issued certificate",
)
def admin_revoke_certificate(
    certificate_id: int,
    req: AdminCertificateRevokeRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CertificateResponse:
    """Revoke certificate legitimacy."""
    cert = CertificateService.revoke_admin_certificate(
        db, certificate_id=certificate_id, req=req
    )
    return serialize_certificate(cert)


# ============================================================================
# Admin Review Moderation Endpoints
# ============================================================================

@router.get(
    "/reviews",
    response_model=CourseReviewListResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: List all student course reviews with status filter",
)
def admin_list_reviews(
    status_filter: ReviewStatus | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseReviewListResponse:
    """Audit and moderate reviews submitted by students."""
    items, total = CourseReviewService.admin_list_reviews(
        db, status_filter=status_filter, page=page, per_page=per_page
    )
    return CourseReviewListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_review(r) for r in items],
    )


@router.post(
    "/reviews/{review_id}/moderate",
    response_model=CourseReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: Moderate (approve, reject, hide) a course review",
)
def admin_moderate_review(
    review_id: int,
    req: AdminReviewModerateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseReviewResponse:
    """Moderate review visibility on the platform."""
    review = CourseReviewService.admin_moderate_review(
        db, admin_user=current_admin, review_id=review_id, req=req
    )
    return serialize_review(review)


@router.delete(
    "/reviews/{review_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: Permanently delete a review",
)
def admin_delete_review(
    review_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Permanently delete an abusive or spam review."""
    CourseReviewService.admin_delete_review(db, review_id=review_id)
    return MessageResponse(message="Review permanently deleted.")
