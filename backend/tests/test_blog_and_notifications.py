"""Comprehensive test suite for Phase 9: Blogs, In-App Notifications & Platform Settings / Audit Trail.

Covers:
1. Blog category management with Admin authorization gating.
2. Blog article creation, tag & keyword search, slug retrieval, and clap counter.
3. Blog authorization (Student blocked, cross-instructor edit blocked, author soft-delete).
4. In-app notification lifecycle (listing, unread count badge, mark-as-read, mark-all-read).
5. Admin announcement broadcast to student population with audit logging.
6. System settings key-value store and security audit trail inspection.
"""

from datetime import datetime, timezone
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.blog_and_notification import (
    BlogCategory,
    BlogPost,
    BlogPostStatus,
    Notification,
    NotificationType,
    SystemSetting,
)
from app.models.user import AuditLog, User, UserProfile, UserRole, UserStatus
from app.services.blog_and_notification import NotificationService


@pytest.fixture(scope="module")
def app_client():
    """Module-scoped FastAPI test client."""
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db():
    """Function-scoped database session."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def unique_str(prefix: str = "item") -> str:
    """Generate unique string for testing."""
    return f"{prefix}_{uuid.uuid4().hex[:6]}"


def func_now(db):
    """Return naive UTC datetime."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def helper_get_admin_token(client: TestClient) -> str:
    """Get access token for the seed admin."""
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def helper_create_and_login_user(
    client: TestClient, db, role: UserRole = UserRole.STUDENT
) -> tuple[str, User]:
    """Create a verified active user with role and login."""
    rand = uuid.uuid4().hex[:8]
    email = f"{role.value}_{rand}@example.com"
    pwd = "Password123!"
    public_code = f"U{rand[:6].upper()}"

    user = User(
        email=email,
        password_hash=hash_password(pwd),
        role=role,
        status=UserStatus.ACTIVE,
        public_code=public_code,
        email_verified_at=func_now(db),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        full_name=f"Test {role.value.capitalize()} {rand[:4]}",
        headline="Senior Software Engineer & Mentor",
        bio="Passionate developer teaching the next generation of engineers in Bangladesh.",
    )
    db.add(profile)
    db.commit()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pwd},
    )
    assert res.status_code == 200
    return res.json()["access_token"], user


# ============================================================================
# 1. Blog Categories Tests
# ============================================================================

def test_blog_category_crud_and_validation(app_client: TestClient, db):
    """Admin can create and update blog categories; Students are rejected (403 Forbidden)."""
    admin_token = helper_get_admin_token(app_client)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    cat_name = f"Web Dev {uuid.uuid4().hex[:4]}"

    # Non-admin rejected
    res_forbidden = app_client.post(
        "/api/v1/blogs/categories",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"name": cat_name, "description": "All about web development"},
    )
    assert res_forbidden.status_code == 403

    # Admin creates category
    res_create = app_client.post(
        "/api/v1/blogs/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": cat_name, "description": "All about web development"},
    )
    assert res_create.status_code == 201
    created_cat = res_create.json()
    assert created_cat["name"] == cat_name
    category_id = created_cat["id"]

    # Public list includes category
    res_list = app_client.get("/api/v1/blogs/categories")
    assert res_list.status_code == 200
    cat_names = [c["name"] for c in res_list.json()]
    assert cat_name in cat_names

    # Admin updates category
    res_update = app_client.put(
        f"/api/v1/blogs/categories/{category_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"{cat_name} Updated", "description": "Updated description"},
    )
    assert res_update.status_code == 200
    assert res_update.json()["name"] == f"{cat_name} Updated"


# ============================================================================
# 2. Blog Post Authoring, Search & Clap Tests
# ============================================================================

def test_blog_post_authoring_search_and_clap(app_client: TestClient, db):
    """Instructor creates article; public searches by tag/keyword, views detail, and claps."""
    admin_token = helper_get_admin_token(app_client)
    inst_token, inst_user = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)

    # 1. Create a category
    cat_res = app_client.post(
        "/api/v1/blogs/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"AI & ML {uuid.uuid4().hex[:4]}", "description": "Artificial Intelligence"},
    )
    assert cat_res.status_code == 201
    category_id = cat_res.json()["id"]

    # 2. Instructor authors a published blog post
    title = f"Building Local LLM Assistants in Python {uuid.uuid4().hex[:4]}"
    post_res = app_client.post(
        "/api/v1/blogs",
        headers={"Authorization": f"Bearer {inst_token}"},
        json={
            "category_id": category_id,
            "title": title,
            "subtitle": "Step-by-step architecture for local inference with Ollama and LangChain.",
            "content": "In this comprehensive guide, we explore how to deploy local LLMs securely on your workstation using Python and LangChain.",
            "read_time_minutes": 8,
            "tags": ["Ollama", "LangChain", "AI"],
            "status": "published",
        },
    )
    assert post_res.status_code == 201
    post_data = post_res.json()
    slug = post_data["slug"]
    assert post_data["title"] == title
    assert post_data["status"] == "published"
    assert post_data["claps_count"] == 0
    assert post_data["author"]["full_name"] is not None

    # 3. Public list contains article
    res_list = app_client.get("/api/v1/blogs")
    assert res_list.status_code == 200
    items = res_list.json()["items"]
    slugs = [item["slug"] for item in items]
    assert slug in slugs

    # 4. Search by tag
    res_tag = app_client.get("/api/v1/blogs?tag=Ollama")
    assert res_tag.status_code == 200
    tag_slugs = [item["slug"] for item in res_tag.json()["items"]]
    assert slug in tag_slugs

    # 5. Search by keyword
    res_search = app_client.get("/api/v1/blogs?search=Local+LLM")
    assert res_search.status_code == 200
    search_slugs = [item["slug"] for item in res_search.json()["items"]]
    assert slug in search_slugs

    # 6. Retrieve article detail by slug
    res_detail = app_client.get(f"/api/v1/blogs/{slug}")
    assert res_detail.status_code == 200
    detail_data = res_detail.json()
    assert detail_data["title"] == title
    assert "comprehensive guide" in detail_data["content"]
    assert detail_data["author"]["designation"] == "Senior Software Engineer & Mentor"

    # 7. Clap for article
    res_clap1 = app_client.post(f"/api/v1/blogs/{slug}/clap")
    assert res_clap1.status_code == 200
    assert res_clap1.json()["claps_count"] == 1

    res_clap2 = app_client.post(f"/api/v1/blogs/{slug}/clap")
    assert res_clap2.status_code == 200
    assert res_clap2.json()["claps_count"] == 2


# ============================================================================
# 3. Blog Authorization & Soft Delete Tests
# ============================================================================

def test_blog_post_permissions_and_soft_delete(app_client: TestClient, db):
    """Students cannot author posts; other instructors cannot edit; author or admin can soft-delete."""
    admin_token = helper_get_admin_token(app_client)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    inst1_token, inst1 = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst2_token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)

    # 1. Create category
    cat_res = app_client.post(
        "/api/v1/blogs/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"Career Advice {uuid.uuid4().hex[:4]}"},
    )
    category_id = cat_res.json()["id"]

    # 2. Student cannot author post
    res_student_post = app_client.post(
        "/api/v1/blogs",
        headers={"Authorization": f"Bearer {student_token}"},
        json={
            "category_id": category_id,
            "title": "My Student Journey",
            "content": "Here is what I learned in class today.",
        },
    )
    assert res_student_post.status_code == 403

    # 3. Instructor 1 creates post
    res_inst_post = app_client.post(
        "/api/v1/blogs",
        headers={"Authorization": f"Bearer {inst1_token}"},
        json={
            "category_id": category_id,
            "title": f"Freelancing on Upwork from Dhaka {uuid.uuid4().hex[:4]}",
            "content": "A detailed strategy guide on winning client contracts.",
            "status": "published",
        },
    )
    assert res_inst_post.status_code == 201
    post_id = res_inst_post.json()["id"]
    slug = res_inst_post.json()["slug"]

    # 4. Instructor 2 cannot edit Instructor 1's post
    res_cross_edit = app_client.put(
        f"/api/v1/blogs/{post_id}",
        headers={"Authorization": f"Bearer {inst2_token}"},
        json={"title": "Hacked Title"},
    )
    assert res_cross_edit.status_code == 403

    # 5. Instructor 1 updates their own post
    res_own_edit = app_client.put(
        f"/api/v1/blogs/{post_id}",
        headers={"Authorization": f"Bearer {inst1_token}"},
        json={"subtitle": "Winning client contracts with verified proposals."},
    )
    assert res_own_edit.status_code == 200
    assert res_own_edit.json()["subtitle"] == "Winning client contracts with verified proposals."

    # 6. Author deletes post
    res_del = app_client.delete(
        f"/api/v1/blogs/{post_id}",
        headers={"Authorization": f"Bearer {inst1_token}"},
    )
    assert res_del.status_code == 204

    # 7. Post no longer accessible by slug
    res_get_deleted = app_client.get(f"/api/v1/blogs/{slug}")
    assert res_get_deleted.status_code == 404


# ============================================================================
# 4. In-App Notifications Tests
# ============================================================================

def test_in_app_notifications_lifecycle(app_client: TestClient, db):
    """User receives notification, reads it, badge count updates, and mark-all-read clears unread status."""
    student_token, student_user = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Unread count initially 0
    res_badge0 = app_client.get(
        "/api/v1/notifications/unread-count",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_badge0.status_code == 200
    assert res_badge0.json()["unread_count"] == 0

    # 2. Dispatch a notification
    notif1 = NotificationService.create_notification(
        db=db,
        user_id=student_user.id,
        title="Payment Confirmed",
        message="Your enrollment in Full-Stack Web Development is now active.",
        notification_type=NotificationType.PAYMENT_SUCCESS,
        action_url="/video-learning",
    )

    # 3. Badge count is now 1
    res_badge1 = app_client.get(
        "/api/v1/notifications/unread-count",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_badge1.status_code == 200
    assert res_badge1.json()["unread_count"] == 1

    # 4. List notifications
    res_list = app_client.get(
        "/api/v1/notifications/my",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_list.status_code == 200
    list_data = res_list.json()
    assert list_data["total"] >= 1
    assert list_data["items"][0]["title"] == "Payment Confirmed"
    assert list_data["items"][0]["is_read"] is False

    # 5. Mark single notification as read
    res_read = app_client.post(
        f"/api/v1/notifications/{notif1.id}/mark-read",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_read.status_code == 200
    assert res_read.json()["is_read"] is True

    # 6. Badge count drops to 0
    res_badge_cleared = app_client.get(
        "/api/v1/notifications/unread-count",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_badge_cleared.json()["unread_count"] == 0

    # 7. Add 2 more notifications and test mark-all-read
    NotificationService.create_notification(
        db=db,
        user_id=student_user.id,
        title="Live Class Starts in 15 Minutes",
        message="Your MERN stack live mentor session is beginning.",
        notification_type=NotificationType.LIVE_CLASS_REMINDER,
    )
    NotificationService.create_notification(
        db=db,
        user_id=student_user.id,
        title="Assignment Graded",
        message="Your React Hooks assignment received 95/100.",
        notification_type=NotificationType.ASSIGNMENT_GRADED,
    )

    res_badge2 = app_client.get(
        "/api/v1/notifications/unread-count",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_badge2.json()["unread_count"] == 2

    res_mark_all = app_client.post(
        "/api/v1/notifications/mark-all-read",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_mark_all.status_code == 200
    assert res_mark_all.json()["marked_count"] == 2

    # Verify badge is 0 again
    res_badge3 = app_client.get(
        "/api/v1/notifications/unread-count",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_badge3.json()["unread_count"] == 0


# ============================================================================
# 5. Admin Notification Broadcast Tests
# ============================================================================

def test_admin_notification_broadcast(app_client: TestClient, db):
    """Admin broadcasts announcements to student cohort; Students cannot broadcast."""
    admin_token = helper_get_admin_token(app_client)
    student1_token, student1 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student2_token, student2 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # Student cannot broadcast
    res_forbidden = app_client.post(
        "/api/v1/admin/notifications/broadcast",
        headers={"Authorization": f"Bearer {student1_token}"},
        json={
            "title": "Fake Announcement",
            "message": "Classes cancelled today.",
        },
    )
    assert res_forbidden.status_code == 403

    # Admin broadcasts announcement
    announcement_title = f"Platform Maintenance Notice {uuid.uuid4().hex[:4]}"
    res_broadcast = app_client.post(
        "/api/v1/admin/notifications/broadcast",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "title": announcement_title,
            "message": "Scheduled maintenance tonight between 2:00 AM and 3:00 AM BST.",
            "target_role": "student",
            "action_url": "/",
        },
    )
    assert res_broadcast.status_code == 201
    broadcast_data = res_broadcast.json()
    assert broadcast_data["success"] is True
    assert broadcast_data["recipient_count"] >= 2

    # Both students received announcement
    for token in [student1_token, student2_token]:
        res_inbox = app_client.get(
            "/api/v1/notifications/my",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res_inbox.status_code == 200
        titles = [n["title"] for n in res_inbox.json()["items"]]
        assert announcement_title in titles


# ============================================================================
# 6. Admin System Settings & Audit Logs Tests
# ============================================================================

def test_admin_system_settings_and_audit_trail(app_client: TestClient, db):
    """Admin updates platform settings; audit log records action; non-admins are rejected (403)."""
    admin_token = helper_get_admin_token(app_client)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Non-admin blocked from settings and audit logs
    res_set_block = app_client.get(
        "/api/v1/admin/settings",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_set_block.status_code == 403

    res_audit_block = app_client.get(
        "/api/v1/admin/audit-logs",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_audit_block.status_code == 403

    # 2. Admin sets a system setting
    setting_key = f"quiz_pass_threshold_{uuid.uuid4().hex[:4]}"
    res_put_setting = app_client.put(
        f"/api/v1/admin/settings/{setting_key}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "value": "75",
            "description": "Default minimum passing score for all certification quizzes",
        },
    )
    assert res_put_setting.status_code == 200
    setting_data = res_put_setting.json()
    assert setting_data["key"] == setting_key
    assert setting_data["value"] == "75"

    # 3. Admin lists settings and finds the setting
    res_get_settings = app_client.get(
        "/api/v1/admin/settings",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_get_settings.status_code == 200
    keys = [s["key"] for s in res_get_settings.json()]
    assert setting_key in keys

    # 4. Admin inspects audit logs and verifies setting_update action was recorded
    res_audit = app_client.get(
        "/api/v1/admin/audit-logs?action=setting_update",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_audit.status_code == 200
    audit_data = res_audit.json()
    assert audit_data["total"] >= 1
    actions = [log["action"] for log in audit_data["items"]]
    assert "setting_update" in actions
