"""API Endpoints for Administrative System Settings, Audit Logs & Notification Broadcast (Phase 9)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.models.user import User
from app.schemas.blog_and_notification import (
    NotificationBroadcastRequest,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.services.blog_and_notification import (
    NotificationService,
    SystemSettingsService,
)

router = APIRouter(prefix="/admin", tags=["Admin System, Settings & Audit Logs"])


# ============================================================================
# 1. Notification Broadcast
# ============================================================================

@router.post(
    "/notifications/broadcast",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Broadcast announcement to platform users (Admin only)",
)
def broadcast_notification(
    data: NotificationBroadcastRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Send an in-app announcement to all users or specific roles."""
    count = NotificationService.broadcast_notification(
        db=db,
        title=data.title,
        message=data.message,
        target_role=data.target_role,
        action_url=data.action_url,
        admin_id=current_admin.id,
    )
    return {
        "success": True,
        "recipient_count": count,
        "message": f"Successfully dispatched announcement to {count} users.",
    }


# ============================================================================
# 2. Platform Settings
# ============================================================================

@router.get(
    "/settings",
    response_model=list[SystemSettingResponse],
    summary="List all platform settings (Admin only)",
)
def list_system_settings(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Retrieve all configurable platform settings."""
    return SystemSettingsService.get_all_settings(db=db)


@router.put(
    "/settings/{key}",
    response_model=SystemSettingResponse,
    summary="Update or create a system setting (Admin only)",
)
def update_system_setting(
    key: str,
    data: SystemSettingUpdate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Set or update key-value platform configuration."""
    return SystemSettingsService.set_setting(
        db=db,
        key=key,
        value=data.value,
        description=data.description,
        admin_id=current_admin.id,
    )
