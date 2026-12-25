"""API endpoints for Certificates & Public Verification (Phase 8)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_student_or_higher
from app.models.certificate_and_review import Certificate
from app.models.user import User
from app.schemas.certificate_and_review import (
    CertificateListResponse,
    CertificateResponse,
    PublicCertificateVerifyResponse,
)
from app.services.certificate_and_review import CertificateService

router = APIRouter(prefix="/certificates", tags=["Certificates & Verification"])


def serialize_certificate(cert: Certificate) -> CertificateResponse:
    """Serializes Certificate ORM model into CertificateResponse schema."""
    return CertificateResponse(
        id=cert.id,
        certificate_number=cert.certificate_number,
        student_id=cert.student_id,
        student_name=cert.student_name,
        course_id=cert.course_id,
        course_title=cert.course_title,
        enrollment_id=cert.enrollment_id,
        title=cert.title,
        issue_date=cert.issue_date,
        pdf_path=cert.pdf_path,
        verification_url=cert.verification_url,
        is_revoked=cert.is_revoked,
        revoked_reason=cert.revoked_reason,
        revoked_at=cert.revoked_at,
        created_at=cert.created_at,
        updated_at=cert.updated_at,
    )


# ============================================================================
# Public Certificate Verification (No Auth Required)
# ============================================================================

@router.get(
    "/verify/{certificate_number}",
    response_model=PublicCertificateVerifyResponse,
    status_code=status.HTTP_200_OK,
    summary="Publicly verify authenticity of a course completion certificate",
)
def verify_certificate_public(
    certificate_number: str,
    db: Session = Depends(get_db),
) -> PublicCertificateVerifyResponse:
    """Public endpoint allowing employers and students to verify valid certificate credentials."""
    return CertificateService.verify_public_certificate(db, certificate_number=certificate_number)


# ============================================================================
# Student Certificate Endpoints
# ============================================================================

@router.post(
    "/claim/{course_slug}",
    response_model=CertificateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enrolled student claims certificate upon completing course requirements",
)
def claim_certificate(
    course_slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> CertificateResponse:
    """Claims course completion certificate if curriculum completion criteria is met."""
    cert = CertificateService.claim_student_certificate(db, student=current_user, course_slug=course_slug)
    return serialize_certificate(cert)


@router.get(
    "/my-certificates",
    response_model=CertificateListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated student's earned certificates",
)
def get_my_certificates(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> CertificateListResponse:
    """Lists student's verifiable completion certificates."""
    items, total = CertificateService.get_student_certificates(
        db, student_id=current_user.id, page=page, per_page=per_page
    )
    return CertificateListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_certificate(c) for c in items],
    )
