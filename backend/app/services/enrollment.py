"""Domain service for Student Enrollment, Video Learning Access Control & Progress Tracking (Phase 4).

Enforces:
- Strict access control: Non-enrolled and revoked students cannot access classroom lessons or materials (403 Forbidden).
- Admin and assigned instructor access bypass.
- Free-course self-enrollment and duplicate prevention.
- Admin manual enrollment grants and revocation.
- Video playback tracking (watched_seconds, last_watched_at, last_lesson_id).
- Dynamic progress calculation (progress_percent = (completed_lessons / total_published_lessons) * 100).
- Automatic course completion when progress reaches 100%.
"""

from datetime import datetime, timezone
import math
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.course import (
    ApprovalStatus,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseSection,
    PublishStatus,
)
from app.models.enrollment import (
    AccessSource,
    Enrollment,
    EnrollmentStatus,
    LessonMaterial,
    LessonProgress,
)
from app.models.user import User, UserProfile, UserRole, UserStatus
from app.schemas.enrollment import (
    AdminEnrollmentGrantRequest,
    ClassroomLessonItem,
    ClassroomResponse,
    ClassroomSectionItem,
    EnrollmentResponse,
    LessonMaterialCreateRequest,
    LessonMaterialResponse,
    LessonProgressResponse,
)
from app.services.audit import log_security_event


def get_utc_now() -> datetime:
    """Return naive UTC timestamp matching MySQL DateTime column format."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ============================================================================
# Access Verification & Gating Helpers
# ============================================================================

def verify_student_course_access(
    db: Session,
    user: User,
    course_id: int,
) -> Enrollment | None:
    """Verify that a user has active learning access to the given course.

    Access Rules:
    - Admins always bypass enrollment checks.
    - Instructors assigned to the course with is_active=True bypass checks.
    - Students (and all other users) MUST possess an active or completed enrollment.
    - Revoked, refunded, or nonexistent enrollments return 403 Forbidden.
    """
    if user.role == UserRole.ADMIN:
        return None

    if user.role == UserRole.INSTRUCTOR:
        assignment = (
            db.query(CourseInstructor)
            .filter(
                CourseInstructor.course_id == course_id,
                CourseInstructor.instructor_id == user.id,
                CourseInstructor.is_active.is_(True),
            )
            .first()
        )
        if assignment:
            return None

    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.student_id == user.id,
            Enrollment.course_id == course_id,
        )
        .first()
    )

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not enrolled in this course. Access to learning materials is forbidden.",
        )

    if enrollment.status == EnrollmentStatus.REVOKED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your enrollment in this course has been revoked by administration.",
        )

    if enrollment.status == EnrollmentStatus.REFUNDED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This course enrollment was refunded and is no longer accessible.",
        )

    if enrollment.status not in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active course enrollment required.",
        )

    return enrollment


# ============================================================================
# Enrollment Management
# ============================================================================

def get_enrollment_by_id(db: Session, enrollment_id: int) -> Enrollment:
    """Retrieve an enrollment by its primary key."""
    enrollment = (
        db.query(Enrollment)
        .options(
            joinedload(Enrollment.student).joinedload(User.profile),
            joinedload(Enrollment.course),
            joinedload(Enrollment.last_lesson),
        )
        .filter(Enrollment.id == enrollment_id)
        .first()
    )
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found.",
        )
    return enrollment


def enroll_student_in_course(
    db: Session,
    student_id: int,
    course_id: int,
    access_source: AccessSource = AccessSource.FREE_ENROLLMENT,
    payment_id: int | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Enrollment:
    """Enroll a student in a course.

    - Free enrollment is only permitted if the course is free (price_bdt == 0 or discount_price_bdt == 0).
    - If an active or completed enrollment already exists, it is returned idempotently.
    - If a revoked enrollment exists, it can be re-activated if free or admin granted.
    """
    student = db.query(User).filter(User.id == student_id, User.status == UserStatus.ACTIVE).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active student account not found.",
        )

    course = (
        db.query(Course)
        .filter(
            Course.id == course_id,
            Course.publish_status == PublishStatus.PUBLISHED,
            Course.approval_status == ApprovalStatus.APPROVED,
            Course.deleted_at.is_(None),
        )
        .first()
    )
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found or is currently not published for enrollment.",
        )

    # Check pricing for free self-enrollment
    is_free = (
        course.price_bdt == 0.0
        or (course.discount_price_bdt is not None and course.discount_price_bdt == 0.0)
    )

    if access_source == AccessSource.FREE_ENROLLMENT and not is_free:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This course requires payment. Please complete checkout to enroll.",
        )

    existing = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
        .first()
    )

    now = get_utc_now()
    if existing:
        if existing.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED):
            return existing

        # Reactivate revoked or refunded enrollment
        existing.status = EnrollmentStatus.ACTIVE
        existing.access_source = access_source
        existing.payment_id = payment_id
        existing.enrolled_at = now
        existing.updated_at = now
        db.commit()
        db.refresh(existing)

        log_security_event(
            db,
            action="enrollment_reactivated",
            entity_type="enrollment",
            entity_id=existing.id,
            actor_user_id=student_id,
            actor_role="student",
            after_state={"course_id": course.id, "access_source": access_source.value},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return existing

    enrollment = Enrollment(
        student_id=student_id,
        course_id=course_id,
        payment_id=payment_id,
        access_source=access_source,
        status=EnrollmentStatus.ACTIVE,
        progress_percent=0.00,
        enrolled_at=now,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)

    log_security_event(
        db,
        action="enrollment_created",
        entity_type="enrollment",
        entity_id=enrollment.id,
        actor_user_id=student_id,
        actor_role="student",
        after_state={"course_id": course.id, "access_source": access_source.value},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return enrollment


def admin_grant_enrollment(
    db: Session,
    data: AdminEnrollmentGrantRequest,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Enrollment:
    """Manually grant course enrollment to a student (Admin only)."""
    student = db.query(User).filter(User.id == data.student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    course = db.query(Course).filter(Course.id == data.course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found.",
        )

    existing = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == data.student_id, Enrollment.course_id == data.course_id)
        .first()
    )

    now = get_utc_now()
    if existing:
        existing.status = data.status
        existing.access_source = data.access_source
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        target = existing
    else:
        target = Enrollment(
            student_id=data.student_id,
            course_id=data.course_id,
            access_source=data.access_source,
            status=data.status,
            progress_percent=0.00,
            enrolled_at=now,
        )
        db.add(target)
        db.commit()
        db.refresh(target)

    log_security_event(
        db,
        action="admin_enrollment_granted",
        entity_type="enrollment",
        entity_id=target.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"student_id": student.id, "course_id": course.id, "status": data.status.value},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return target


def admin_update_enrollment_status(
    db: Session,
    enrollment_id: int,
    new_status: EnrollmentStatus,
    reason: str | None,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Enrollment:
    """Revoke or restore student enrollment (Admin only)."""
    enrollment = get_enrollment_by_id(db, enrollment_id)
    old_status = enrollment.status
    enrollment.status = new_status
    enrollment.updated_at = get_utc_now()

    if new_status == EnrollmentStatus.COMPLETED and not enrollment.completed_at:
        enrollment.completed_at = get_utc_now()
        enrollment.progress_percent = 100.00
    elif new_status == EnrollmentStatus.ACTIVE and old_status == EnrollmentStatus.COMPLETED:
        enrollment.completed_at = None

    db.commit()
    db.refresh(enrollment)

    log_security_event(
        db,
        action="admin_enrollment_status_changed",
        entity_type="enrollment",
        entity_id=enrollment_id,
        actor_user_id=admin_id,
        actor_role="admin",
        before_state={"status": old_status.value},
        after_state={"status": new_status.value, "reason": reason},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return enrollment


def list_student_enrollments(
    db: Session,
    student_id: int,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Enrollment], int]:
    """List enrolled courses for the logged-in student."""
    query = (
        db.query(Enrollment)
        .options(
            joinedload(Enrollment.course).joinedload(Course.category),
            joinedload(Enrollment.last_lesson),
        )
        .filter(
            Enrollment.student_id == student_id,
            Enrollment.status.in_([EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED]),
        )
        .order_by(Enrollment.enrolled_at.desc())
    )

    total = query.count()
    enrollments = query.offset((page - 1) * page_size).limit(page_size).all()
    return enrollments, total


def list_admin_enrollments(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    course_id: int | None = None,
    student_id: int | None = None,
    status: EnrollmentStatus | None = None,
    search: str | None = None,
) -> tuple[list[Enrollment], int]:
    """Administrative list of enrollments with filtering."""
    query = (
        db.query(Enrollment)
        .options(
            joinedload(Enrollment.student).joinedload(User.profile),
            joinedload(Enrollment.course),
            joinedload(Enrollment.last_lesson),
        )
    )

    if course_id:
        query = query.filter(Enrollment.course_id == course_id)
    if student_id:
        query = query.filter(Enrollment.student_id == student_id)
    if status:
        query = query.filter(Enrollment.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.join(Enrollment.student).join(User.profile).filter(
            UserProfile.full_name.ilike(pattern) | User.email.ilike(pattern)
        )

    total = query.count()
    enrollments = query.order_by(Enrollment.enrolled_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return enrollments, total


def check_student_course_enrollment_status(
    db: Session,
    student_id: int,
    course_id: int,
) -> dict[str, Any]:
    """Check whether a student is enrolled in a specific course."""
    enrollment = (
        db.query(Enrollment)
        .filter(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
        .first()
    )
    if not enrollment:
        return {"is_enrolled": False, "status": None, "progress_percent": 0.0}

    return {
        "is_enrolled": enrollment.status in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED),
        "status": enrollment.status,
        "progress_percent": float(enrollment.progress_percent),
        "last_lesson_id": enrollment.last_lesson_id,
        "enrollment_id": enrollment.id,
    }


# ============================================================================
# Classroom View & Video Playback Delivery
# ============================================================================

def get_student_classroom_view(
    db: Session,
    user: User,
    course_slug: str,
) -> dict[str, Any]:
    """Gated classroom curriculum and video player view.

    - Verifies active enrollment or instructor/admin bypass.
    - Delivers full video_url for all published approved lessons only to authorized users.
    - Attaches lesson progress (watched_seconds, is_completed) and downloadable materials.
    """
    course = (
        db.query(Course)
        .filter(
            Course.slug == course_slug,
            Course.publish_status == PublishStatus.PUBLISHED,
            Course.approval_status == ApprovalStatus.APPROVED,
            Course.deleted_at.is_(None),
        )
        .first()
    )
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found or is currently not published.",
        )

    # Verify access (raises 403 if unauthorized)
    enrollment = verify_student_course_access(db, user, course.id)

    # Fetch approved & published sections
    sections = (
        db.query(CourseSection)
        .filter(
            CourseSection.course_id == course.id,
            CourseSection.approval_status == ApprovalStatus.APPROVED,
            CourseSection.publish_status == PublishStatus.PUBLISHED,
            CourseSection.deleted_at.is_(None),
        )
        .order_by(CourseSection.sort_order.asc())
        .all()
    )

    # Load progress map if enrollment exists
    progress_map: dict[int, LessonProgress] = {}
    if enrollment:
        records = (
            db.query(LessonProgress)
            .filter(LessonProgress.enrollment_id == enrollment.id)
            .all()
        )
        for r in records:
            progress_map[r.lesson_id] = r

    sections_data: list[dict[str, Any]] = []
    total_lessons = 0
    completed_lessons = 0

    for sec in sections:
        lessons = (
            db.query(CourseLesson)
            .filter(
                CourseLesson.section_id == sec.id,
                CourseLesson.approval_status == ApprovalStatus.APPROVED,
                CourseLesson.publish_status == PublishStatus.PUBLISHED,
                CourseLesson.deleted_at.is_(None),
            )
            .order_by(CourseLesson.sort_order.asc())
            .all()
        )

        lessons_data: list[dict[str, Any]] = []
        for l in lessons:
            total_lessons += 1
            prog = progress_map.get(l.id)
            is_comp = prog.is_completed if prog else False
            if is_comp:
                completed_lessons += 1

            # Fetch approved downloadable materials
            materials = (
                db.query(LessonMaterial)
                .filter(
                    LessonMaterial.lesson_id == l.id,
                    LessonMaterial.approval_status == ApprovalStatus.APPROVED,
                    LessonMaterial.publish_status == PublishStatus.PUBLISHED,
                )
                .all()
            )
            materials_data = [
                {
                    "id": m.id,
                    "lesson_id": m.lesson_id,
                    "title": m.title,
                    "file_path": m.file_path,
                    "mime_type": m.mime_type,
                    "file_size_bytes": m.file_size_bytes,
                }
                for m in materials
            ]

            lessons_data.append({
                "id": l.id,
                "title": l.title,
                "slug": l.slug,
                "description": l.description,
                "learning_objectives": l.learning_objectives,
                "lesson_type": l.lesson_type,
                "video_url": l.video_url,  # Authorized access: exposed to enrolled students
                "video_duration_seconds": l.video_duration_seconds,
                "is_preview": l.is_preview,
                "sort_order": l.sort_order,
                "watched_seconds": prog.watched_seconds if prog else 0,
                "is_completed": is_comp,
                "completed_at": prog.completed_at if prog else None,
                "materials": materials_data,
            })

        sections_data.append({
            "id": sec.id,
            "title": sec.title,
            "description": sec.description,
            "sort_order": sec.sort_order,
            "lessons": lessons_data,
        })

    enrollment_id = enrollment.id if enrollment else 0
    enrollment_status = enrollment.status if enrollment else EnrollmentStatus.ACTIVE
    progress_percent = float(enrollment.progress_percent) if enrollment else 0.0
    last_lesson_id = enrollment.last_lesson_id if enrollment else None

    return {
        "course_id": course.id,
        "course_title": course.title,
        "course_slug": course.slug,
        "course_thumbnail": course.thumbnail_path,
        "enrollment_id": enrollment_id,
        "enrollment_status": enrollment_status,
        "progress_percent": progress_percent,
        "last_lesson_id": last_lesson_id,
        "total_lessons": total_lessons,
        "completed_lessons": completed_lessons,
        "sections": sections_data,
    }


# ============================================================================
# Video Progress & Completion Tracking
# ============================================================================

def update_lesson_playback_progress(
    db: Session,
    user: User,
    lesson_id: int,
    watched_seconds: int,
) -> LessonProgress:
    """Update heartbeat playback timestamp and enrollment's last_lesson_id."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found.",
        )

    enrollment = verify_student_course_access(db, user, lesson.course_id)
    if not enrollment:
        # Admin or instructor viewing lesson does not update student progress
        return LessonProgress(
            enrollment_id=0,
            lesson_id=lesson_id,
            watched_seconds=watched_seconds,
            is_completed=False,
            last_watched_at=get_utc_now(),
        )

    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.enrollment_id == enrollment.id, LessonProgress.lesson_id == lesson_id)
        .first()
    )

    now = get_utc_now()
    if not progress:
        progress = LessonProgress(
            enrollment_id=enrollment.id,
            lesson_id=lesson_id,
            watched_seconds=watched_seconds,
            is_completed=False,
            last_watched_at=now,
        )
        db.add(progress)
    else:
        # Keep highest watched seconds
        progress.watched_seconds = max(progress.watched_seconds, watched_seconds)
        progress.last_watched_at = now

    enrollment.last_lesson_id = lesson_id
    enrollment.updated_at = now
    db.commit()
    db.refresh(progress)
    return progress


def toggle_lesson_completion(
    db: Session,
    user: User,
    lesson_id: int,
    is_completed: bool,
) -> tuple[LessonProgress, float, EnrollmentStatus]:
    """Mark a lesson complete or incomplete, and dynamically recalculate overall course progress."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found.",
        )

    enrollment = verify_student_course_access(db, user, lesson.course_id)
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Progress tracking requires a student enrollment.",
        )

    progress = (
        db.query(LessonProgress)
        .filter(LessonProgress.enrollment_id == enrollment.id, LessonProgress.lesson_id == lesson_id)
        .first()
    )

    now = get_utc_now()
    if not progress:
        progress = LessonProgress(
            enrollment_id=enrollment.id,
            lesson_id=lesson_id,
            watched_seconds=0,
            is_completed=is_completed,
            completed_at=now if is_completed else None,
            last_watched_at=now,
        )
        db.add(progress)
    else:
        progress.is_completed = is_completed
        progress.completed_at = now if is_completed else None
        progress.last_watched_at = now

    # Recalculate progress percentage
    total_lessons = (
        db.query(CourseLesson)
        .filter(
            CourseLesson.course_id == lesson.course_id,
            CourseLesson.approval_status == ApprovalStatus.APPROVED,
            CourseLesson.publish_status == PublishStatus.PUBLISHED,
            CourseLesson.deleted_at.is_(None),
        )
        .count()
    )

    db.flush()

    completed_lessons = (
        db.query(LessonProgress)
        .join(CourseLesson, CourseLesson.id == LessonProgress.lesson_id)
        .filter(
            LessonProgress.enrollment_id == enrollment.id,
            LessonProgress.is_completed.is_(True),
            CourseLesson.approval_status == ApprovalStatus.APPROVED,
            CourseLesson.publish_status == PublishStatus.PUBLISHED,
            CourseLesson.deleted_at.is_(None),
        )
        .count()
    )

    if total_lessons > 0:
        percent = round((completed_lessons / total_lessons) * 100.0, 2)
        if percent > 100.0:
            percent = 100.00
    else:
        percent = 100.00

    enrollment.progress_percent = percent
    enrollment.last_lesson_id = lesson_id
    enrollment.updated_at = now

    if percent >= 100.0:
        enrollment.status = EnrollmentStatus.COMPLETED
        if not enrollment.completed_at:
            enrollment.completed_at = now
    elif enrollment.status == EnrollmentStatus.COMPLETED and percent < 100.0:
        enrollment.status = EnrollmentStatus.ACTIVE
        enrollment.completed_at = None

    db.commit()
    db.refresh(progress)
    db.refresh(enrollment)

    return progress, float(enrollment.progress_percent), enrollment.status


# ============================================================================
# Lesson Materials
# ============================================================================

def list_lesson_materials(
    db: Session,
    user: User,
    lesson_id: int,
) -> list[LessonMaterial]:
    """Retrieve downloadable materials attached to a lesson.

    - If the lesson is marked as preview, unauthenticated or unenrolled users may view materials.
    - Otherwise, active enrollment (or instructor/admin bypass) is required.
    """
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found.",
        )

    if not lesson.is_preview:
        verify_student_course_access(db, user, lesson.course_id)

    materials = (
        db.query(LessonMaterial)
        .filter(
            LessonMaterial.lesson_id == lesson_id,
            LessonMaterial.approval_status == ApprovalStatus.APPROVED,
            LessonMaterial.publish_status == PublishStatus.PUBLISHED,
        )
        .all()
    )
    return materials


def create_lesson_material(
    db: Session,
    lesson_id: int,
    data: LessonMaterialCreateRequest,
    user: User,
) -> LessonMaterial:
    """Attach downloadable resource to lesson (Admin or assigned Instructor)."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found.",
        )

    if user.role != UserRole.ADMIN:
        assignment = (
            db.query(CourseInstructor)
            .filter(
                CourseInstructor.course_id == lesson.course_id,
                CourseInstructor.instructor_id == user.id,
                CourseInstructor.is_active.is_(True),
                CourseInstructor.can_edit_curriculum.is_(True),
            )
            .first()
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to attach materials to this lesson.",
            )

    material = LessonMaterial(
        lesson_id=lesson_id,
        title=data.title,
        file_path=data.file_path,
        mime_type=data.mime_type,
        file_size_bytes=data.file_size_bytes,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        uploaded_by=user.id,
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    return material


# ============================================================================
# Response Formatter
# ============================================================================

def build_enrollment_response(enrollment: Enrollment) -> EnrollmentResponse:
    """Build standardized EnrollmentResponse from Enrollment ORM model."""
    student_name = None
    student_email = None
    student_code = None

    if enrollment.student:
        student_email = enrollment.student.email
        student_code = enrollment.student.public_code
        if enrollment.student.profile:
            student_name = enrollment.student.profile.full_name

    course_title = enrollment.course.title if enrollment.course else "Unknown Course"
    course_slug = enrollment.course.slug if enrollment.course else ""
    course_thumbnail = enrollment.course.thumbnail_path if enrollment.course else None
    last_lesson_title = enrollment.last_lesson.title if enrollment.last_lesson else None

    return EnrollmentResponse(
        id=enrollment.id,
        student_id=enrollment.student_id,
        student_name=student_name,
        student_email=student_email,
        student_code=student_code,
        course_id=enrollment.course_id,
        course_title=course_title,
        course_slug=course_slug,
        course_thumbnail=course_thumbnail,
        access_source=enrollment.access_source,
        status=enrollment.status,
        progress_percent=float(enrollment.progress_percent),
        last_lesson_id=enrollment.last_lesson_id,
        last_lesson_title=last_lesson_title,
        enrolled_at=enrollment.enrolled_at,
        completed_at=enrollment.completed_at,
    )
