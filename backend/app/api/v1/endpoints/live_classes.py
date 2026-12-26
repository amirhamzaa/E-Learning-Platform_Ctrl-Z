"""API endpoints for Student Live Classes, Session Join & Attendance Tracking (Phase 6).

Enforces:
- Enrollment Verification: Student must be actively enrolled in the course (403 Forbidden).
- Scheduled & Live class visibility: Access to Google Meet links.
- Automatic attendance marking upon joining a live class.
- Personal attendance analytics and class recordings archive.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    require_student_or_higher,
)
from app.models.user import User
from app.schemas.live_class import (
    ClassRecordingResponse,
    LiveClassJoinResponse,
    LiveClassResponse,
    StudentAttendanceSummaryResponse,
)
from app.services.live_class import (
    get_student_attendance_summary,
    join_live_class,
    list_course_recordings_student,
    list_student_live_classes,
)

router = APIRouter(tags=["Live Classes & Student Attendance"])


@router.get(
    "/courses/{slug}/live-classes",
    response_model=list[LiveClassResponse],
    status_code=status.HTTP_200_OK,
    summary="List scheduled and ongoing live classes for an enrolled student",
)
def get_student_course_live_classes(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> list[LiveClassResponse]:
    """Retrieve scheduled live sessions for a course with attendance status.
    
    Unenrolled students receive HTTP 403 Forbidden.
    """
    return list_student_live_classes(db, course_slug=slug, user=current_user)


@router.post(
    "/live-classes/{live_class_id}/join",
    response_model=LiveClassJoinResponse,
    status_code=status.HTTP_200_OK,
    summary="Join live Google Meet class and record attendance",
)
def handle_join_live_class(
    live_class_id: int,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> LiveClassJoinResponse:
    """Enrolled student enters live class session. Automatically marks student attendance."""
    return join_live_class(db, live_class_id=live_class_id, user=current_user)


@router.get(
    "/courses/{slug}/recordings",
    response_model=list[ClassRecordingResponse],
    status_code=status.HTTP_200_OK,
    summary="Browse published class recordings library for an enrolled student",
)
def get_student_course_recordings(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> list[ClassRecordingResponse]:
    """Retrieve archived 1080p live session recordings for an enrolled student."""
    return list_course_recordings_student(db, course_slug=slug, user=current_user)


@router.get(
    "/courses/{slug}/my-attendance",
    response_model=StudentAttendanceSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get student personal attendance rate, counts, and session log",
)
def get_my_attendance(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> StudentAttendanceSummaryResponse:
    """View personal attendance metrics: present, late, absent, excused, and percentage."""
    return get_student_attendance_summary(db, course_slug=slug, user=current_user)
