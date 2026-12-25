"""API endpoints for Course Reviews & Star Ratings (Phase 8)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_student_or_higher
from app.models.certificate_and_review import CourseReview
from app.models.user import User
from app.schemas.certificate_and_review import (
    CourseReviewCreateOrUpdateRequest,
    CourseReviewResponse,
    CourseReviewsOverviewResponse,
)
from app.services.certificate_and_review import CourseReviewService

router = APIRouter(prefix="/courses", tags=["Course Reviews & Ratings"])


def serialize_review(r: CourseReview) -> CourseReviewResponse:
    """Serializes CourseReview ORM model into CourseReviewResponse schema."""
    return CourseReviewResponse(
        id=r.id,
        course_id=r.course_id,
        course_title=r.course.title if r.course else None,
        student_id=r.student_id,
        student_name=r.student.full_name if r.student else "Student",
        student_avatar=r.student.profile.avatar_path if (r.student and r.student.profile) else None,
        rating=r.rating,
        review_text=r.review_text,
        status=r.status,
        moderated_by_admin_id=r.moderated_by_admin_id,
        moderation_note=r.moderation_note,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


# ============================================================================
# Public Review Endpoints (No Auth Required)
# ============================================================================

@router.get(
    "/{slug}/reviews",
    response_model=CourseReviewsOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get aggregated ratings, distribution and approved student reviews for a course",
)
def get_course_reviews(
    slug: str,
    db: Session = Depends(get_db),
) -> CourseReviewsOverviewResponse:
    """Publicly viewable ratings summary, star distribution breakdown, and testimonials."""
    return CourseReviewService.get_course_reviews_overview(db, course_slug=slug)


# ============================================================================
# Enrolled Student Review Endpoints
# ============================================================================

@router.post(
    "/{slug}/reviews",
    response_model=CourseReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit or update course rating and written review (Enrolled students only)",
)
def submit_course_review(
    slug: str,
    req: CourseReviewCreateOrUpdateRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> CourseReviewResponse:
    """Allows enrolled students to rate (1 to 5 stars) and review a course."""
    review = CourseReviewService.submit_or_update_review(
        db, student=current_user, course_slug=slug, req=req
    )
    return serialize_review(review)


@router.get(
    "/{slug}/my-review",
    response_model=CourseReviewResponse | None,
    status_code=status.HTTP_200_OK,
    summary="Get student's own review for a course",
)
def get_my_course_review(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> CourseReviewResponse | None:
    """Fetch existing submitted review for the current student."""
    review = CourseReviewService.get_student_review_for_course(
        db, student=current_user, course_slug=slug
    )
    if not review:
        return None
    return serialize_review(review)
