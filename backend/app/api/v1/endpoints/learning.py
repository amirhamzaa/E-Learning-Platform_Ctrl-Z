"""API endpoints for Video Learning Classroom, Playback Tracking & Materials (Phase 4).

Enforces:
- Classroom access gating: Enrolled students only, or assigned instructor/admin bypass.
- Unenrolled access attempt returns 403 Forbidden.
- Real-time video playback tracking (watched_seconds).
- Lesson completion toggling with dynamic overall progress recalculation.
"""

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
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse
from app.schemas.enrollment import (
    ClassroomResponse,
    LessonCompletionToggleRequest,
    LessonMaterialCreateRequest,
    LessonMaterialResponse,
    LessonProgressResponse,
    ProgressUpdateRequest,
)
from app.services.enrollment import (
    create_lesson_material,
    get_student_classroom_view,
    list_lesson_materials,
    toggle_lesson_completion,
    update_lesson_playback_progress,
)

router = APIRouter(prefix="/learning", tags=["Learning & Video Classroom"])


@router.get(
    "/courses/{slug}/classroom",
    response_model=ClassroomResponse,
    status_code=status.HTTP_200_OK,
    summary="Get gated classroom curriculum, video URLs, and playback state",
)
def get_course_classroom(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomResponse:
    """Retrieve full video classroom for an enrolled student.

    - Returns approved published sections, lessons with authenticated video URLs.
    - Attaches progress indicators (watched_seconds, is_completed) for the current student.
    - Admins and assigned instructors bypass enrollment requirements.
    - Unenrolled students receive HTTP 403 Forbidden.
    """
    classroom_data = get_student_classroom_view(db, user=current_user, course_slug=slug)
    return ClassroomResponse(**classroom_data)


@router.post(
    "/progress",
    response_model=LessonProgressResponse,
    status_code=status.HTTP_200_OK,
    summary="Update playback progress (heartbeat/seek)",
)
def update_playback_progress(
    data: ProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LessonProgressResponse:
    """Send heartbeat / video playback timestamp update for a lesson.

    Updates watched_seconds and updates the student's last active lesson pointer.
    """
    progress = update_lesson_playback_progress(
        db,
        user=current_user,
        lesson_id=data.lesson_id,
        watched_seconds=data.watched_seconds,
    )
    return LessonProgressResponse.model_validate(progress)


@router.post(
    "/lessons/{lesson_id}/complete",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="Toggle lesson completion and recalculate overall progress",
)
def toggle_completion(
    lesson_id: int,
    data: LessonCompletionToggleRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Mark a lesson complete or incomplete.

    Dynamically recalculates the student's enrollment progress_percent.
    If progress reaches 100%, marks enrollment as COMPLETED.
    """
    progress, progress_percent, enrollment_status = toggle_lesson_completion(
        db,
        user=current_user,
        lesson_id=lesson_id,
        is_completed=data.is_completed,
    )
    return {
        "success": True,
        "lesson_id": lesson_id,
        "is_completed": progress.is_completed,
        "completed_at": progress.completed_at,
        "progress_percent": progress_percent,
        "enrollment_status": enrollment_status,
    }


@router.get(
    "/lessons/{lesson_id}/materials",
    response_model=list[LessonMaterialResponse],
    status_code=status.HTTP_200_OK,
    summary="Get downloadable materials for a lesson",
)
def get_materials(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LessonMaterialResponse]:
    """Retrieve downloadable attachments and resource links for a lesson.

    Requires active enrollment unless the lesson is marked as preview.
    """
    materials = list_lesson_materials(db, user=current_user, lesson_id=lesson_id)
    return [LessonMaterialResponse.model_validate(m) for m in materials]


@router.post(
    "/lessons/{lesson_id}/materials",
    response_model=LessonMaterialResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Attach downloadable material to a lesson (Admin or assigned Instructor)",
)
def add_material(
    lesson_id: int,
    data: LessonMaterialCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LessonMaterialResponse:
    """Attach downloadable files or resources to a curriculum lesson."""
    material = create_lesson_material(db, lesson_id=lesson_id, data=data, user=current_user)
    return LessonMaterialResponse.model_validate(material)
