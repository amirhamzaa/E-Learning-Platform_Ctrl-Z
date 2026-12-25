"""Pydantic schemas for Certificates & Course Reviews/Ratings (Phase 8)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.certificate_and_review import ReviewStatus


# ============================================================================
# Certificate Schemas
# ============================================================================

class AdminCertificateIssueRequest(BaseModel):
    student_id: int = Field(..., gt=0, examples=[1])
    course_id: int = Field(..., gt=0, examples=[1])
    title: str | None = Field(default=None, max_length=255, examples=["Certificate of Professional Excellence"])


class AdminCertificateRevokeRequest(BaseModel):
    revoked_reason: str = Field(..., min_length=5, max_length=1000, examples=["Academic integrity violation."])


class CertificateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    certificate_number: str
    student_id: int
    student_name: str
    course_id: int
    course_title: str
    enrollment_id: int | None = None
    title: str
    issue_date: datetime
    pdf_path: str | None = None
    verification_url: str | None = None
    is_revoked: bool
    revoked_reason: str | None = None
    revoked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PublicCertificateVerifyResponse(BaseModel):
    certificate_number: str
    student_name: str
    course_title: str
    title: str
    issue_date: datetime
    is_valid: bool
    is_revoked: bool
    revoked_reason: str | None = None
    verification_status: str  # "VALID" | "REVOKED"


class CertificateListResponse(BaseModel):
    total: int
    page: int
    per_page: int
    items: list[CertificateResponse]


# ============================================================================
# Course Review & Rating Schemas
# ============================================================================

class CourseReviewCreateOrUpdateRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5, examples=[5])
    review_text: str | None = Field(default=None, max_length=2000, examples=["Exceptional mentorship and production-grade projects."])


class AdminReviewModerateRequest(BaseModel):
    status: ReviewStatus = Field(..., examples=["approved"])
    moderation_note: str | None = Field(default=None, max_length=1000, examples=["Verified helpful student testimonial."])


class CourseReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_title: str | None = None
    student_id: int
    student_name: str
    student_avatar: str | None = None
    rating: int
    review_text: str | None = None
    status: ReviewStatus
    moderated_by_admin_id: int | None = None
    moderation_note: str | None = None
    created_at: datetime
    updated_at: datetime


class StarDistributionItem(BaseModel):
    stars: int
    count: int
    percent: int


class CourseReviewsOverviewResponse(BaseModel):
    course_id: int
    course_title: str
    average_rating: float
    total_reviews: int
    distribution: list[StarDistributionItem]
    reviews: list[CourseReviewResponse]


class CourseReviewListResponse(BaseModel):
    total: int
    page: int
    per_page: int
    items: list[CourseReviewResponse]
