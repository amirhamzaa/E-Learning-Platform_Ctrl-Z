"""Domain service for Certificates & Course Reviews/Ratings (Phase 8)."""

from datetime import datetime, timezone
import secrets
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.certificate_and_review import Certificate, CourseReview, ReviewStatus
from app.models.course import Course, CourseLesson, CourseSection, PublishStatus
from app.models.enrollment import Enrollment, EnrollmentStatus, LessonProgress
from app.models.user import User, UserRole
from app.schemas.certificate_and_review import (
    AdminCertificateIssueRequest,
    AdminCertificateRevokeRequest,
    AdminReviewModerateRequest,
    CourseReviewCreateOrUpdateRequest,
    CourseReviewResponse,
    CourseReviewsOverviewResponse,
    PublicCertificateVerifyResponse,
    StarDistributionItem,
)


class CertificateService:
    """Handles verified certificate generation, eligibility checks, verification, and revocation."""

    @staticmethod
    def generate_certificate_number() -> str:
        """Generates unique certificate number e.g. CERT-20261119-A4F791."""
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = secrets.token_hex(3).upper()
        return f"CERT-{date_str}-{suffix}"

    @classmethod
    def claim_student_certificate(
        cls,
        db: Session,
        student: User,
        course_slug: str,
    ) -> Certificate:
        """Enrolled student claims their completion certificate upon fulfilling criteria."""
        # 1. Fetch course
        course = db.scalar(
            select(Course).where(
                Course.slug == course_slug,
                Course.deleted_at.is_(None),
            )
        )
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Course not found",
            )

        # 2. Check student enrollment
        enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.student_id == student.id,
                Enrollment.course_id == course.id,
            )
        )
        if not enrollment or enrollment.status not in [EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be an actively enrolled student in this course to claim a certificate",
            )

        # 3. Check existing certificate (idempotent claim)
        existing_cert = db.scalar(
            select(Certificate).where(
                Certificate.student_id == student.id,
                Certificate.course_id == course.id,
            )
        )
        if existing_cert and not existing_cert.is_revoked:
            return existing_cert

        # 4. Verify curriculum completion criteria
        # Fetch all published lesson IDs in the course
        lesson_ids = list(
            db.scalars(
                select(CourseLesson.id)
                .join(CourseSection, CourseLesson.section_id == CourseSection.id)
                .where(
                    CourseSection.course_id == course.id,
                    CourseSection.publish_status == PublishStatus.PUBLISHED,
                    CourseLesson.publish_status == PublishStatus.PUBLISHED,
                )
            ).all()
        )

        if lesson_ids:
            completed_count = db.scalar(
                select(func.count(LessonProgress.id)).where(
                    LessonProgress.enrollment_id == enrollment.id,
                    LessonProgress.lesson_id.in_(lesson_ids),
                    LessonProgress.is_completed.is_(True),
                )
            ) or 0

            if completed_count < len(lesson_ids):
                # Calculate percentage
                progress_pct = int((completed_count / len(lesson_ids)) * 100)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Course completion criteria not met. You have completed {completed_count}/{len(lesson_ids)} lessons ({progress_pct}%). 100% completion is required.",
                )

        # 5. Generate and issue certificate
        cert_number = cls.generate_certificate_number()
        student_name = student.full_name
        course_title = course.title
        title = f"Certificate of Completion — {course_title}"
        verification_url = f"/verify-certificate/{cert_number}"

        cert = Certificate(
            certificate_number=cert_number,
            student_id=student.id,
            course_id=course.id,
            enrollment_id=enrollment.id,
            title=title,
            student_name=student_name,
            course_title=course_title,
            issue_date=datetime.now(timezone.utc),
            verification_url=verification_url,
            is_revoked=False,
        )
        db.add(cert)

        # Mark enrollment completed
        enrollment.status = EnrollmentStatus.COMPLETED
        db.commit()
        db.refresh(cert)
        return cert

    @classmethod
    def issue_admin_certificate(
        cls,
        db: Session,
        admin_user: User,
        req: AdminCertificateIssueRequest,
    ) -> Certificate:
        """Admin manually grants and issues a certificate to a student."""
        student = db.scalar(select(User).where(User.id == req.student_id))
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student not found",
            )

        course = db.scalar(select(Course).where(Course.id == req.course_id))
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Course not found",
            )

        # Find enrollment if any
        enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.student_id == student.id,
                Enrollment.course_id == course.id,
            )
        )

        existing_cert = db.scalar(
            select(Certificate).where(
                Certificate.student_id == student.id,
                Certificate.course_id == course.id,
            )
        )
        if existing_cert:
            if existing_cert.is_revoked:
                # Un-revoke if re-issued
                existing_cert.is_revoked = False
                existing_cert.revoked_reason = None
                existing_cert.revoked_at = None
                db.commit()
                db.refresh(existing_cert)
            return existing_cert

        cert_number = cls.generate_certificate_number()
        student_name = student.full_name
        course_title = course.title
        title = req.title or f"Certificate of Professional Achievement — {course_title}"
        verification_url = f"/verify-certificate/{cert_number}"

        cert = Certificate(
            certificate_number=cert_number,
            student_id=student.id,
            course_id=course.id,
            enrollment_id=enrollment.id if enrollment else None,
            title=title,
            student_name=student_name,
            course_title=course_title,
            issue_date=datetime.now(timezone.utc),
            verification_url=verification_url,
            is_revoked=False,
        )
        db.add(cert)
        if enrollment:
            enrollment.status = EnrollmentStatus.COMPLETED
        db.commit()
        db.refresh(cert)
        return cert

    @classmethod
    def verify_public_certificate(
        cls,
        db: Session,
        certificate_number: str,
    ) -> PublicCertificateVerifyResponse:
        """Publicly verifies certificate legitimacy by certificate number (No auth required)."""
        cert = db.scalar(
            select(Certificate).where(Certificate.certificate_number == certificate_number)
        )
        if not cert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Certificate not found or invalid certificate ID",
            )

        is_valid = not cert.is_revoked
        return PublicCertificateVerifyResponse(
            certificate_number=cert.certificate_number,
            student_name=cert.student_name,
            course_title=cert.course_title,
            title=cert.title,
            issue_date=cert.issue_date,
            is_valid=is_valid,
            is_revoked=cert.is_revoked,
            revoked_reason=cert.revoked_reason,
            verification_status="VALID" if is_valid else "REVOKED",
        )

    @classmethod
    def revoke_admin_certificate(
        cls,
        db: Session,
        certificate_id: int,
        req: AdminCertificateRevokeRequest,
    ) -> Certificate:
        """Admin revokes a certificate for academic policy or fraud violations."""
        cert = db.scalar(select(Certificate).where(Certificate.id == certificate_id))
        if not cert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Certificate not found",
            )

        cert.is_revoked = True
        cert.revoked_reason = req.revoked_reason
        cert.revoked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(cert)
        return cert

    @classmethod
    def get_student_certificates(
        cls,
        db: Session,
        student_id: int,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Certificate], int]:
        """Lists student earned certificates."""
        query = (
            select(Certificate)
            .options(joinedload(Certificate.course))
            .where(Certificate.student_id == student_id)
            .order_by(desc(Certificate.issue_date))
        )
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).all())
        return items, total

    @classmethod
    def list_admin_certificates(
        cls,
        db: Session,
        search: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Certificate], int]:
        """Admin listing of all platform certificates."""
        query = (
            select(Certificate)
            .options(joinedload(Certificate.student), joinedload(Certificate.course))
            .order_by(desc(Certificate.created_at))
        )
        if search:
            pattern = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Certificate.certificate_number.ilike(pattern),
                    Certificate.student_name.ilike(pattern),
                    Certificate.course_title.ilike(pattern),
                )
            )

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).all())
        return items, total


class CourseReviewService:
    """Handles course rating submission, eligibility gating, aggregated metrics, and admin moderation."""

    @classmethod
    def submit_or_update_review(
        cls,
        db: Session,
        student: User,
        course_slug: str,
        req: CourseReviewCreateOrUpdateRequest,
    ) -> CourseReview:
        """Enrolled student creates or updates their review and rating for a course."""
        # 1. Fetch course
        course = db.scalar(
            select(Course).where(
                Course.slug == course_slug,
                Course.deleted_at.is_(None),
            )
        )
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Course not found",
            )

        # 2. ELIGIBILITY GATE: Student must have active or completed enrollment
        enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.student_id == student.id,
                Enrollment.course_id == course.id,
            )
        )
        if not enrollment or enrollment.status not in [EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be an actively enrolled student in this course to submit a review",
            )

        # 3. Check existing review
        existing = db.scalar(
            select(CourseReview).where(
                CourseReview.student_id == student.id,
                CourseReview.course_id == course.id,
            )
        )

        if existing:
            existing.rating = req.rating
            existing.review_text = req.review_text
            existing.status = ReviewStatus.APPROVED
            db.commit()
            db.refresh(existing)
            return existing

        review = CourseReview(
            course_id=course.id,
            student_id=student.id,
            rating=req.rating,
            review_text=req.review_text,
            status=ReviewStatus.APPROVED,
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        return review

    @classmethod
    def get_student_review_for_course(
        cls,
        db: Session,
        student: User,
        course_slug: str,
    ) -> CourseReview | None:
        """Retrieves student's existing review for a course."""
        course = db.scalar(select(Course).where(Course.slug == course_slug))
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

        return db.scalar(
            select(CourseReview)
            .options(joinedload(CourseReview.student))
            .where(
                CourseReview.course_id == course.id,
                CourseReview.student_id == student.id,
            )
        )

    @classmethod
    def get_course_reviews_overview(
        cls,
        db: Session,
        course_slug: str,
    ) -> CourseReviewsOverviewResponse:
        """Computes aggregate star distribution and lists approved reviews for public course view."""
        course = db.scalar(select(Course).where(Course.slug == course_slug))
        if not course:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

        reviews = list(
            db.scalars(
                select(CourseReview)
                .options(joinedload(CourseReview.student))
                .where(
                    CourseReview.course_id == course.id,
                    CourseReview.status == ReviewStatus.APPROVED,
                )
                .order_by(desc(CourseReview.created_at))
            ).all()
        )

        total_reviews = len(reviews)
        if total_reviews > 0:
            avg_rating = round(sum(r.rating for r in reviews) / total_reviews, 2)
        else:
            avg_rating = 0.0

        # Calculate 5-star down to 1-star distribution
        distribution = []
        for star in [5, 4, 3, 2, 1]:
            count = sum(1 for r in reviews if r.rating == star)
            pct = int((count / total_reviews) * 100) if total_reviews > 0 else 0
            distribution.append(StarDistributionItem(stars=star, count=count, percent=pct))

        serialized_reviews = []
        for r in reviews:
            serialized_reviews.append(
                CourseReviewResponse(
                    id=r.id,
                    course_id=r.course_id,
                    course_title=course.title,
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
            )

        return CourseReviewsOverviewResponse(
            course_id=course.id,
            course_title=course.title,
            average_rating=avg_rating,
            total_reviews=total_reviews,
            distribution=distribution,
            reviews=serialized_reviews,
        )

    @classmethod
    def admin_list_reviews(
        cls,
        db: Session,
        status_filter: ReviewStatus | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[CourseReview], int]:
        """Admin listing of reviews across courses with moderation filtering."""
        query = (
            select(CourseReview)
            .options(
                joinedload(CourseReview.student),
                joinedload(CourseReview.course),
            )
            .order_by(desc(CourseReview.created_at))
        )
        if status_filter:
            query = query.where(CourseReview.status == status_filter)

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).all())
        return items, total

    @classmethod
    def admin_moderate_review(
        cls,
        db: Session,
        admin_user: User,
        review_id: int,
        req: AdminReviewModerateRequest,
    ) -> CourseReview:
        """Admin approves, rejects, or hides a student review."""
        review = db.scalar(
            select(CourseReview)
            .options(
                joinedload(CourseReview.student),
                joinedload(CourseReview.course),
            )
            .where(CourseReview.id == review_id)
        )
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            )

        review.status = req.status
        review.moderated_by_admin_id = admin_user.id
        review.moderation_note = req.moderation_note
        db.commit()
        db.refresh(review)
        return review

    @classmethod
    def admin_delete_review(
        cls,
        db: Session,
        review_id: int,
    ) -> None:
        """Admin permanently removes a review."""
        review = db.scalar(select(CourseReview).where(CourseReview.id == review_id))
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            )
        db.delete(review)
        db.commit()
