"""API endpoints for Instructor & Admin Live Class Scheduling, Attendance & Recordings (Phase 6).

Enforces:
- Instructor Course Access: Instructors must be actively assigned to the course.
- Admins possess full platform access.
- Live class scheduling with Google Meet links.
- Attendance roster management & batch status evaluation.
- Class recordings upload and publication control.
"""

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_client_user_agent,
    get_db,
    require_instructor,
)
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.live_class import (
    AttendanceRecordResponse,
    BatchAttendanceMarkRequest,
    ClassAttendanceRosterResponse,
    ClassRecordingCreate,
    ClassRecordingResponse,
    ClassRecordingUpdate,
    LiveClassCreate,
    LiveClassResponse,
    LiveClassUpdate,
)
from app.services.live_class import (
    create_class_recording,
    create_live_class,
    delete_class_recording,
    delete_live_class,
    get_class_attendance_roster,
    list_course_recordings_instructor,
    list_instructor_live_classes,
    mark_batch_attendance,
    update_class_recording,
    update_live_class,
)

router = APIRouter(prefix="/instructor", tags=["Instructor Live Classes & Attendance"])


# ============================================================================
# Live Classes
# ============================================================================

@router.post(
    "/courses/{course_id}/live-classes",
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a live class with Google Meet link",
)
def handle_create_live_class(
    course_id: int,
    payload: LiveClassCreate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Schedule a live class session with title, timings, and Google Meet URL."""
    live_class = create_live_class(
        db,
        course_id=course_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": live_class.id,
        "course_id": live_class.course_id,
        "title": live_class.title,
        "scheduled_start_at": live_class.scheduled_start_at.isoformat(),
        "scheduled_end_at": live_class.scheduled_end_at.isoformat(),
        "meeting_provider": live_class.meeting_provider,
        "meeting_url": live_class.meeting_url,
        "status": live_class.status.value,
    }


@router.get(
    "/courses/{course_id}/live-classes",
    response_model=list[LiveClassResponse],
    status_code=status.HTTP_200_OK,
    summary="List all course live classes for faculty",
)
def handle_list_course_live_classes(
    course_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[LiveClassResponse]:
    """List scheduled, live, and completed sessions in workspace."""
    return list_instructor_live_classes(db, course_id=course_id, user=current_user)


@router.put(
    "/live-classes/{live_class_id}",
    status_code=status.HTTP_200_OK,
    summary="Update live class schedule, meeting URL, or status",
)
def handle_update_live_class(
    live_class_id: int,
    payload: LiveClassUpdate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update title, time, Google Meet link, or session status."""
    c = update_live_class(
        db,
        live_class_id=live_class_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": c.id,
        "title": c.title,
        "scheduled_start_at": c.scheduled_start_at.isoformat(),
        "scheduled_end_at": c.scheduled_end_at.isoformat(),
        "meeting_url": c.meeting_url,
        "status": c.status.value,
    }


@router.delete(
    "/live-classes/{live_class_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete / cancel a live class",
)
def handle_delete_live_class(
    live_class_id: int,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Cancel and soft-delete a scheduled class."""
    delete_live_class(
        db,
        live_class_id=live_class_id,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(message="Live class cancelled successfully.")


# ============================================================================
# Attendance Roster & Batch Evaluation
# ============================================================================

@router.get(
    "/live-classes/{live_class_id}/attendance",
    response_model=ClassAttendanceRosterResponse,
    status_code=status.HTTP_200_OK,
    summary="Get attendance roster for a live class",
)
def handle_get_class_attendance(
    live_class_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> ClassAttendanceRosterResponse:
    """View full student attendance list with present/late/absent counts."""
    return get_class_attendance_roster(db, live_class_id=live_class_id, user=current_user)


@router.post(
    "/live-classes/{live_class_id}/attendance",
    response_model=list[AttendanceRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="Batch mark attendance for a live class",
)
def handle_mark_batch_attendance(
    live_class_id: int,
    payload: BatchAttendanceMarkRequest,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[AttendanceRecordResponse]:
    """Mark attendance statuses (present, absent, late, excused) for multiple students."""
    return mark_batch_attendance(
        db,
        live_class_id=live_class_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )


# ============================================================================
# Class Recordings
# ============================================================================

@router.post(
    "/courses/{course_id}/recordings",
    status_code=status.HTTP_201_CREATED,
    summary="Upload / link a class recording",
)
def handle_create_recording(
    course_id: int,
    payload: ClassRecordingCreate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Attach a session recording with duration metadata."""
    rec = create_class_recording(
        db,
        course_id=course_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": rec.id,
        "course_id": rec.course_id,
        "title": rec.title,
        "video_url": rec.video_url,
        "duration_seconds": rec.duration_seconds,
        "approval_status": rec.approval_status.value,
        "publish_status": rec.publish_status.value,
    }


@router.get(
    "/courses/{course_id}/recordings",
    response_model=list[ClassRecordingResponse],
    status_code=status.HTTP_200_OK,
    summary="List course recordings in faculty workspace",
)
def handle_list_course_recordings(
    course_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[ClassRecordingResponse]:
    """Browse all recordings in course workspace."""
    return list_course_recordings_instructor(db, course_id=course_id, user=current_user)


@router.put(
    "/recordings/{recording_id}",
    status_code=status.HTTP_200_OK,
    summary="Update recording metadata or availability",
)
def handle_update_recording(
    recording_id: int,
    payload: ClassRecordingUpdate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Modify recording title, URL, duration, or availability."""
    rec = update_class_recording(
        db,
        recording_id=recording_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": rec.id,
        "title": rec.title,
        "is_available": rec.is_available,
        "approval_status": rec.approval_status.value,
        "publish_status": rec.publish_status.value,
    }


@router.delete(
    "/recordings/{recording_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a class recording",
)
def handle_delete_recording(
    recording_id: int,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft delete a recording."""
    delete_class_recording(
        db,
        recording_id=recording_id,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(message="Class recording deleted successfully.")
