"""Pydantic schemas for Blog/CMS, Notifications, Platform Settings & Audit Logs (Phase 9)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.blog_and_notification import BlogPostStatus, NotificationType
from app.models.user import UserRole


# ============================================================================
# 1. Blog Category Schemas
# ============================================================================

class BlogCategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: str | None = None
    is_active: bool = True


class BlogCategoryCreate(BlogCategoryBase):
    slug: str | None = Field(None, max_length=100)


class BlogCategoryUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)
    description: str | None = None
    is_active: bool | None = None


class BlogCategoryResponse(BlogCategoryBase):
    id: int
    slug: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# 2. Blog Post Schemas
# ============================================================================

class BlogAuthorBrief(BaseModel):
    id: int
    full_name: str
    avatar_url: str | None = None
    designation: str | None = None
    bio: str | None = None

    model_config = ConfigDict(from_attributes=True)


class BlogPostCreate(BaseModel):
    category_id: int
    title: str = Field(..., min_length=3, max_length=255)
    slug: str | None = Field(None, max_length=255)
    subtitle: str | None = Field(None, max_length=500)
    content: str = Field(..., min_length=10)
    cover_image_path: str | None = None
    cover_caption: str | None = None
    read_time_minutes: int = Field(5, ge=1, le=120)
    tags: list[str] = []
    status: BlogPostStatus = BlogPostStatus.DRAFT


class BlogPostUpdate(BaseModel):
    category_id: int | None = None
    title: str | None = Field(None, min_length=3, max_length=255)
    slug: str | None = Field(None, max_length=255)
    subtitle: str | None = Field(None, max_length=500)
    content: str | None = Field(None, min_length=10)
    cover_image_path: str | None = None
    cover_caption: str | None = None
    read_time_minutes: int | None = Field(None, ge=1, le=120)
    tags: list[str] | None = None
    status: BlogPostStatus | None = None


class BlogPostResponse(BaseModel):
    id: int
    category_id: int
    category_name: str
    author_id: int
    author: BlogAuthorBrief
    title: str
    slug: str
    subtitle: str | None = None
    cover_image_path: str | None = None
    cover_caption: str | None = None
    read_time_minutes: int
    tags: list[str] | None = None
    claps_count: int
    status: BlogPostStatus
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BlogPostDetailResponse(BlogPostResponse):
    content: str
    related_posts: list[BlogPostResponse] = []


class BlogPostListResponse(BaseModel):
    items: list[BlogPostResponse]
    total: int
    page: int
    limit: int


class BlogClapResponse(BaseModel):
    post_id: int
    slug: str
    claps_count: int
    message: str = "Clap registered successfully"


# ============================================================================
# 3. Notification Schemas
# ============================================================================

class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    notification_type: NotificationType
    action_url: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int
    total: int


class NotificationBroadcastRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    message: str = Field(..., min_length=5)
    target_role: UserRole | None = None
    action_url: str | None = None


class UnreadCountResponse(BaseModel):
    unread_count: int


# ============================================================================
# 4. System Setting Schemas
# ============================================================================

class SystemSettingResponse(BaseModel):
    id: int
    key: str
    value: str
    description: str | None = None
    updated_by_admin_id: int | None = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SystemSettingUpdate(BaseModel):
    value: str
    description: str | None = None


# ============================================================================
# 5. Audit Log Schemas
# ============================================================================

class AuditLogResponse(BaseModel):
    id: int
    actor_user_id: int | None = None
    actor_role: str | None = None
    action: str
    entity_type: str
    entity_id: int | None = None
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    ip_address: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    limit: int
