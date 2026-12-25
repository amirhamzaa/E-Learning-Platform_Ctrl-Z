"""Domain services for Blog/CMS, Notifications, Platform Settings & Audit Logs (Phase 9)."""

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.blog_and_notification import (
    BlogCategory,
    BlogPost,
    BlogPostStatus,
    Notification,
    NotificationType,
    SystemSetting,
)
from app.models.user import AuditLog, User, UserRole, UserStatus
from app.schemas.blog_and_notification import (
    AuditLogListResponse,
    AuditLogResponse,
    BlogAuthorBrief,
    BlogCategoryCreate,
    BlogCategoryResponse,
    BlogCategoryUpdate,
    BlogPostCreate,
    BlogPostDetailResponse,
    BlogPostListResponse,
    BlogPostResponse,
    BlogPostUpdate,
    NotificationListResponse,
    NotificationResponse,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.utils.slug import slugify

logger = logging.getLogger(__name__)


# ============================================================================
# Helper Functions
# ============================================================================

def _build_author_brief(user: User) -> BlogAuthorBrief:
    """Build author profile summary."""
    full_name = user.full_name
    avatar_url = user.profile.avatar_path if user.profile else None
    designation = user.profile.headline if user.profile else None
    bio = user.profile.bio if user.profile else None

    return BlogAuthorBrief(
        id=user.id,
        full_name=full_name,
        avatar_url=avatar_url,
        designation=designation,
        bio=bio,
    )


def _to_blog_response(post: BlogPost) -> BlogPostResponse:
    """Serialize BlogPost to BlogPostResponse."""
    return BlogPostResponse(
        id=post.id,
        category_id=post.category_id,
        category_name=post.category.name if post.category else "General",
        author_id=post.author_id,
        author=_build_author_brief(post.author),
        title=post.title,
        slug=post.slug,
        subtitle=post.subtitle,
        cover_image_path=post.cover_image_path,
        cover_caption=post.cover_caption,
        read_time_minutes=post.read_time_minutes,
        tags=post.tags or [],
        claps_count=post.claps_count,
        status=post.status,
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


# ============================================================================
# 1. Blog Service
# ============================================================================

class BlogService:
    """Business operations for blog categories, articles, and claps."""

    @staticmethod
    def list_categories(db: Session, active_only: bool = True) -> list[BlogCategoryResponse]:
        stmt = select(BlogCategory)
        if active_only:
            stmt = stmt.where(BlogCategory.is_active == True)
        stmt = stmt.order_by(BlogCategory.name.asc())
        categories = db.scalars(stmt).all()
        return [BlogCategoryResponse.model_validate(c) for c in categories]

    @staticmethod
    def create_category(db: Session, data: BlogCategoryCreate) -> BlogCategoryResponse:
        slug = data.slug.strip() if data.slug else slugify(data.name)
        existing = db.scalar(select(BlogCategory).where(BlogCategory.slug == slug))
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category with slug '{slug}' already exists",
            )
        category = BlogCategory(
            name=data.name.strip(),
            slug=slug,
            description=data.description,
            is_active=data.is_active,
        )
        db.add(category)
        db.commit()
        db.refresh(category)
        return BlogCategoryResponse.model_validate(category)

    @staticmethod
    def update_category(db: Session, category_id: int, data: BlogCategoryUpdate) -> BlogCategoryResponse:
        category = db.get(BlogCategory, category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

        if data.name is not None:
            category.name = data.name.strip()
        if data.description is not None:
            category.description = data.description
        if data.is_active is not None:
            category.is_active = data.is_active

        db.commit()
        db.refresh(category)
        return BlogCategoryResponse.model_validate(category)

    @staticmethod
    def list_posts(
        db: Session,
        category_slug: str | None = None,
        tag: str | None = None,
        search: str | None = None,
        status_filter: BlogPostStatus | None = BlogPostStatus.PUBLISHED,
        page: int = 1,
        limit: int = 10,
    ) -> BlogPostListResponse:
        stmt = (
            select(BlogPost)
            .options(
                joinedload(BlogPost.category),
                joinedload(BlogPost.author).joinedload(User.profile),
            )
            .where(BlogPost.deleted_at.is_(None))
        )

        if status_filter:
            stmt = stmt.where(BlogPost.status == status_filter)

        if category_slug:
            stmt = stmt.join(BlogPost.category).where(BlogCategory.slug == category_slug)

        if search:
            search_term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    BlogPost.title.ilike(search_term),
                    BlogPost.subtitle.ilike(search_term),
                    BlogPost.content.ilike(search_term),
                )
            )

        if tag:
            tag_term = f"%{tag.strip()}%"
            stmt = stmt.where(func.json_contains(BlogPost.tags, f'"{tag.strip()}"') | BlogPost.content.ilike(tag_term))

        # Total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = db.scalar(count_stmt) or 0

        # Pagination & Ordering
        offset = (page - 1) * limit
        stmt = stmt.order_by(desc(BlogPost.published_at), desc(BlogPost.created_at)).offset(offset).limit(limit)
        posts = db.scalars(stmt).unique().all()

        return BlogPostListResponse(
            items=[_to_blog_response(p) for p in posts],
            total=total,
            page=page,
            limit=limit,
        )

    @staticmethod
    def get_post_by_slug(db: Session, slug: str, public_only: bool = True) -> BlogPostDetailResponse:
        stmt = (
            select(BlogPost)
            .options(
                joinedload(BlogPost.category),
                joinedload(BlogPost.author).joinedload(User.profile),
            )
            .where(BlogPost.slug == slug, BlogPost.deleted_at.is_(None))
        )
        if public_only:
            stmt = stmt.where(BlogPost.status == BlogPostStatus.PUBLISHED)

        post = db.scalar(stmt)
        if not post:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog post not found")

        # Related posts in same category (up to 3)
        related_stmt = (
            select(BlogPost)
            .options(
                joinedload(BlogPost.category),
                joinedload(BlogPost.author).joinedload(User.profile),
            )
            .where(
                BlogPost.category_id == post.category_id,
                BlogPost.id != post.id,
                BlogPost.status == BlogPostStatus.PUBLISHED,
                BlogPost.deleted_at.is_(None),
            )
            .order_by(desc(BlogPost.published_at))
            .limit(3)
        )
        related_posts = db.scalars(related_stmt).unique().all()

        base_res = _to_blog_response(post)
        return BlogPostDetailResponse(
            **base_res.model_dump(),
            content=post.content,
            related_posts=[_to_blog_response(rp) for rp in related_posts],
        )

    @staticmethod
    def create_post(db: Session, author_id: int, data: BlogPostCreate) -> BlogPostResponse:
        # Validate category
        category = db.get(BlogCategory, data.category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog category not found")

        # Generate unique slug
        base_slug = data.slug.strip() if data.slug else slugify(data.title)
        slug = base_slug
        counter = 1
        while db.scalar(select(BlogPost).where(BlogPost.slug == slug)):
            slug = f"{base_slug}-{counter}"
            counter += 1

        now = datetime.now(timezone.utc)
        published_at = now if data.status == BlogPostStatus.PUBLISHED else None

        post = BlogPost(
            category_id=data.category_id,
            author_id=author_id,
            title=data.title.strip(),
            slug=slug,
            subtitle=data.subtitle.strip() if data.subtitle else None,
            content=data.content,
            cover_image_path=data.cover_image_path,
            cover_caption=data.cover_caption,
            read_time_minutes=data.read_time_minutes,
            tags=data.tags,
            claps_count=0,
            status=data.status,
            published_at=published_at,
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        # Reload with relationships
        stmt = (
            select(BlogPost)
            .options(
                joinedload(BlogPost.category),
                joinedload(BlogPost.author).joinedload(User.profile),
            )
            .where(BlogPost.id == post.id)
        )
        loaded = db.scalar(stmt)
        return _to_blog_response(loaded)

    @staticmethod
    def update_post(
        db: Session,
        post_id: int,
        user_id: int,
        user_role: UserRole,
        data: BlogPostUpdate,
    ) -> BlogPostResponse:
        stmt = (
            select(BlogPost)
            .options(
                joinedload(BlogPost.category),
                joinedload(BlogPost.author).joinedload(User.profile),
            )
            .where(BlogPost.id == post_id, BlogPost.deleted_at.is_(None))
        )
        post = db.scalar(stmt)
        if not post:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog post not found")

        # Authorization: Only author or Admin can edit
        if user_role != UserRole.ADMIN and post.author_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to modify this blog post",
            )

        if data.category_id is not None:
            cat = db.get(BlogCategory, data.category_id)
            if not cat:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
            post.category_id = data.category_id

        if data.title is not None:
            post.title = data.title.strip()
        if data.subtitle is not None:
            post.subtitle = data.subtitle.strip()
        if data.content is not None:
            post.content = data.content
        if data.cover_image_path is not None:
            post.cover_image_path = data.cover_image_path
        if data.cover_caption is not None:
            post.cover_caption = data.cover_caption
        if data.read_time_minutes is not None:
            post.read_time_minutes = data.read_time_minutes
        if data.tags is not None:
            post.tags = data.tags

        if data.status is not None:
            if data.status == BlogPostStatus.PUBLISHED and post.published_at is None:
                post.published_at = datetime.now(timezone.utc)
            post.status = data.status

        db.commit()
        db.refresh(post)
        return _to_blog_response(post)

    @staticmethod
    def delete_post(db: Session, post_id: int, user_id: int, user_role: UserRole) -> None:
        post = db.get(BlogPost, post_id)
        if not post or post.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog post not found")

        if user_role != UserRole.ADMIN and post.author_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this blog post",
            )

        post.deleted_at = datetime.now(timezone.utc)
        db.commit()

    @staticmethod
    def clap_post(db: Session, slug: str) -> int:
        post = db.scalar(
            select(BlogPost).where(
                BlogPost.slug == slug,
                BlogPost.status == BlogPostStatus.PUBLISHED,
                BlogPost.deleted_at.is_(None),
            )
        )
        if not post:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog post not found")

        post.claps_count += 1
        db.commit()
        return post.claps_count


# ============================================================================
# 2. Notification Service
# ============================================================================

class NotificationService:
    """Business operations for user in-app notifications."""

    @staticmethod
    def get_user_notifications(
        db: Session,
        user_id: int,
        unread_only: bool = False,
        limit: int = 50,
    ) -> NotificationListResponse:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.is_read == False)

        stmt = stmt.order_by(desc(Notification.created_at)).limit(limit)
        notifications = db.scalars(stmt).all()

        unread_count = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read == False,
            )
        ) or 0

        total = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
            )
        ) or 0

        return NotificationListResponse(
            items=[NotificationResponse.model_validate(n) for n in notifications],
            unread_count=unread_count,
            total=total,
        )

    @staticmethod
    def get_unread_count(db: Session, user_id: int) -> int:
        count = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read == False,
            )
        ) or 0
        return count

    @staticmethod
    def mark_read(db: Session, notification_id: int, user_id: int) -> NotificationResponse:
        notif = db.get(Notification, notification_id)
        if not notif or notif.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

        if not notif.is_read:
            notif.is_read = True
            notif.read_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(notif)

        return NotificationResponse.model_validate(notif)

    @staticmethod
    def mark_all_read(db: Session, user_id: int) -> int:
        now = datetime.now(timezone.utc)
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id, Notification.is_read == False)
        )
        unread = db.scalars(stmt).all()
        for n in unread:
            n.is_read = True
            n.read_at = now

        db.commit()
        return len(unread)

    @staticmethod
    def create_notification(
        db: Session,
        user_id: int,
        title: str,
        message: str,
        notification_type: NotificationType,
        action_url: str | None = None,
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            title=title.strip(),
            message=message.strip(),
            notification_type=notification_type,
            action_url=action_url,
            is_read=False,
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)
        return notif

    @staticmethod
    def broadcast_notification(
        db: Session,
        title: str,
        message: str,
        target_role: UserRole | None = None,
        action_url: str | None = None,
        admin_id: int | None = None,
    ) -> int:
        user_stmt = select(User.id).where(User.status == UserStatus.ACTIVE)
        if target_role:
            user_stmt = user_stmt.where(User.role == target_role)

        target_user_ids = db.scalars(user_stmt).all()
        if not target_user_ids:
            return 0

        notifications = [
            Notification(
                user_id=uid,
                title=title.strip(),
                message=message.strip(),
                notification_type=NotificationType.SYSTEM_ANNOUNCEMENT,
                action_url=action_url,
                is_read=False,
            )
            for uid in target_user_ids
        ]
        db.add_all(notifications)

        # Record in audit trail
        AuditLogService.log_audit(
            db=db,
            action="notification_broadcast",
            entity_type="notification",
            actor_user_id=admin_id,
            actor_role="admin",
            details={
                "title": title,
                "target_role": target_role.value if target_role else "all",
                "recipient_count": len(target_user_ids),
            },
        )

        db.commit()
        return len(target_user_ids)


# ============================================================================
# 3. System Settings Service
# ============================================================================

class SystemSettingsService:
    """Key-value platform configuration service."""

    @staticmethod
    def get_all_settings(db: Session) -> list[SystemSettingResponse]:
        settings = db.scalars(select(SystemSetting).order_by(SystemSetting.key.asc())).all()
        return [SystemSettingResponse.model_validate(s) for s in settings]

    @staticmethod
    def get_setting(db: Session, key: str, default: str | None = None) -> str | None:
        setting = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
        return setting.value if setting else default

    @staticmethod
    def set_setting(
        db: Session,
        key: str,
        value: str,
        description: str | None = None,
        admin_id: int | None = None,
    ) -> SystemSettingResponse:
        setting = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
        before_value = setting.value if setting else None

        if setting:
            setting.value = value
            if description is not None:
                setting.description = description
            setting.updated_by_admin_id = admin_id
        else:
            setting = SystemSetting(
                key=key,
                value=value,
                description=description,
                updated_by_admin_id=admin_id,
            )
            db.add(setting)

        # Record in audit log
        AuditLogService.log_audit(
            db=db,
            action="setting_update",
            entity_type="system_setting",
            actor_user_id=admin_id,
            actor_role="admin",
            details={
                "key": key,
                "before": before_value,
                "after": value,
            },
        )

        db.commit()
        db.refresh(setting)
        return SystemSettingResponse.model_validate(setting)


# ============================================================================
# 4. Audit Log Service
# ============================================================================

class AuditLogService:
    """Security audit trail recorder and inspector."""

    @staticmethod
    def log_audit(
        db: Session,
        action: str,
        entity_type: str,
        actor_user_id: int | None = None,
        actor_role: str | None = None,
        entity_id: int | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        log_entry = AuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=None,
            after_state=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(log_entry)
        # We don't commit immediately here if inside a wider transaction; caller or session commits
        return log_entry

    @staticmethod
    def list_audit_logs(
        db: Session,
        entity_type: str | None = None,
        action: str | None = None,
        actor_id: int | None = None,
        page: int = 1,
        limit: int = 50,
    ) -> AuditLogListResponse:
        stmt = select(AuditLog)
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if actor_id:
            stmt = stmt.where(AuditLog.actor_user_id == actor_id)

        total_stmt = select(func.count()).select_from(stmt.subquery())
        total = db.scalar(total_stmt) or 0

        offset = (page - 1) * limit
        stmt = stmt.order_by(desc(AuditLog.created_at)).offset(offset).limit(limit)
        logs = db.scalars(stmt).all()

        return AuditLogListResponse(
            items=[
                AuditLogResponse(
                    id=l.id,
                    actor_user_id=l.actor_user_id,
                    actor_role=l.actor_role,
                    action=l.action,
                    entity_type=l.entity_type,
                    entity_id=l.entity_id,
                    before_state=l.before_state,
                    after_state=l.after_state,
                    ip_address=l.ip_address,
                    created_at=l.created_at,
                )
                for l in logs
            ],
            total=total,
            page=page,
            limit=limit,
        )
