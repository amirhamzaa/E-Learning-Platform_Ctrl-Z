"""API Endpoints for User Notifications (Phase 9)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.blog_and_notification import (
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services.blog_and_notification import NotificationService

router = APIRouter(prefix="/notifications", tags=["In-App Notifications"])


@router.get(
    "/my",
    response_model=NotificationListResponse,
    summary="Get authenticated user's notifications",
)
def get_my_notifications(
    unread_only: bool = Query(False, description="Filter only unread notifications"),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Retrieve inbox notifications for the currently logged in user."""
    return NotificationService.get_user_notifications(
        db=db,
        user_id=current_user.id,
        unread_only=unread_only,
        limit=limit,
    )


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    summary="Get unread notification count badge",
)
def get_unread_count(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Get the number of unread notifications for badge rendering."""
    count = NotificationService.get_unread_count(db=db, user_id=current_user.id)
    return UnreadCountResponse(unread_count=count)


@router.post(
    "/{notification_id}/mark-read",
    response_model=NotificationResponse,
    summary="Mark a single notification as read",
)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Mark a specific notification as read."""
    return NotificationService.mark_read(
        db=db,
        notification_id=notification_id,
        user_id=current_user.id,
    )


@router.post(
    "/mark-all-read",
    response_model=dict,
    summary="Mark all user notifications as read",
)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Mark all unread notifications as read."""
    updated = NotificationService.mark_all_read(db=db, user_id=current_user.id)
    return {"success": True, "marked_count": updated}
