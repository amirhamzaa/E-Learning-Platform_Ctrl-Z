"""Comprehensive test suite for Phase 4: Student Enrollment, Video Learning Access Control & Progress Tracking.

Covers:
1. Free course student self-enrollment and idempotency.
2. Paid course self-enrollment restriction (requires checkout).
3. Admin manual enrollment grants and listing with filters.
4. Gated classroom access control (unenrolled students receive 403 Forbidden).
5. Enrolled student classroom access with authenticated video URLs and syllabus.
6. Admin and assigned instructor bypass for classroom access.
7. Video playback progress tracking (watched_seconds and last_lesson pointer).
8. Lesson completion toggling with dynamic progress percent calculation and 100% auto-completion.
9. Admin enrollment revocation immediately cutting classroom and video access.
10. Lesson materials access control.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.course import (
    ApprovalStatus,
    Category,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseLevel,
    CourseSection,
    LessonType,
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


def helper_get_admin_token(client: TestClient) -> str:
    """Get access token for the default seed admin."""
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
    )
    db.add(profile)
    db.commit()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pwd},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return token, user


def func_now(db):
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_error_message(res) -> str:
    """Helper to extract error message from either envelope or detail."""
    data = res.json()
    if "error" in data and isinstance(data["error"], dict) and "message" in data["error"]:
        return data["error"]["message"]
    return data.get("detail", "")


def helper_create_published_course_with_lessons(
    client: TestClient, db, admin_token: str, price_bdt: float = 0.0, num_lessons: int = 2
) -> tuple[int, str, list[int]]:
    """Helper to create a fully approved and published course with sections and lessons."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Category
    cat_res = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("WebDev")},
    )
    cat_id = cat_res.json()["id"]

    # Course
    title = unique_str("NextJS & FastAPI LMS")
    course_res = client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={
            "category_id": cat_id,
            "title": title,
            "price_bdt": price_bdt,
            "discount_price_bdt": 0.0 if price_bdt == 0.0 else None,
        },
    )
    course_id = course_res.json()["id"]
    course_slug = course_res.json()["slug"]

    # Section
    sec_res = client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=admin_headers,
        json={"title": "Module 1: Foundations", "sort_order": 1},
    )
    sec_id = sec_res.json()["id"]

    # Approve section
    db.query(CourseSection).filter(CourseSection.id == sec_id).update({
        "approval_status": ApprovalStatus.APPROVED,
        "publish_status": PublishStatus.PUBLISHED,
    })
    db.commit()

    # Lessons
    lesson_ids = []
    for i in range(1, num_lessons + 1):
        les_res = client.post(
            f"/api/v1/instructor/courses/{course_id}/sections/{sec_id}/lessons",
            headers=admin_headers,
            json={
                "title": f"Lesson {i}: Component Design",
                "lesson_type": "video",
                "video_url": f"https://cdn.example.com/videos/lesson-{i}.mp4",
                "video_duration_seconds": 600,
                "is_preview": (i == 1),  # First lesson preview
                "sort_order": i,
            },
        )
        lid = les_res.json()["id"]
        lesson_ids.append(lid)

        db.query(CourseLesson).filter(CourseLesson.id == lid).update({
            "approval_status": ApprovalStatus.APPROVED,
            "publish_status": PublishStatus.PUBLISHED,
        })
    db.commit()

    # Publish course
    pub_res = client.post(f"/api/v1/admin/courses/{course_id}/publish", headers=admin_headers)
    assert pub_res.status_code == 200

    return course_id, course_slug, lesson_ids


# ============================================================================
# Tests
# ============================================================================

def test_student_self_enrollment_free_course_success_and_idempotency(app_client: TestClient, db):
    """Test that students can self-enroll in free courses and subsequent attempts are idempotent."""
    admin_token = helper_get_admin_token(app_client)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, _ = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=0.0
    )

    # 1. First self-enrollment
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)
    assert enroll_res.status_code == 201
    data = enroll_res.json()
    assert data["student_id"] == student.id
    assert data["course_id"] == course_id
    assert data["status"] == "active"
    assert data["access_source"] == "free_enrollment"
    assert data["progress_percent"] == 0.0

    # 2. Check status endpoint
    status_res = app_client.get(f"/api/v1/student/courses/{course_id}/status", headers=student_headers)
    assert status_res.status_code == 200
    assert status_res.json()["is_enrolled"] is True
    assert status_res.json()["status"] == "active"

    # 3. Idempotent re-enrollment returns existing record
    re_res = app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)
    assert re_res.status_code in (200, 201)
    assert re_res.json()["id"] == data["id"]


def test_student_self_enrollment_paid_course_forbidden(app_client: TestClient, db):
    """Test that paid courses reject direct self-enrollment and require payment checkout."""
    admin_token = helper_get_admin_token(app_client)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, _ = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=6500.0
    )

    enroll_res = app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)
    assert enroll_res.status_code == 400
    assert "requires payment" in get_error_message(enroll_res).lower()


def test_admin_manual_enrollment_grant_and_listing(app_client: TestClient, db):
    """Test that admins can manually grant enrollment to any student and query enrollments."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    _, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    course_id, course_slug, _ = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=8000.0
    )

    grant_res = app_client.post(
        "/api/v1/admin/enrollments",
        headers=admin_headers,
        json={
            "student_id": student.id,
            "course_id": course_id,
            "access_source": "admin_grant",
            "status": "active",
        },
    )
    assert grant_res.status_code == 201
    grant_data = grant_res.json()
    assert grant_data["student_id"] == student.id
    assert grant_data["access_source"] == "admin_grant"
    assert grant_data["status"] == "active"

    # Query admin list
    list_res = app_client.get(
        f"/api/v1/admin/enrollments?course_id={course_id}&student_id={student.id}",
        headers=admin_headers,
    )
    assert list_res.status_code == 200
    assert list_res.json()["meta"]["total"] >= 1


def test_unenrolled_student_blocked_from_classroom(app_client: TestClient, db):
    """Test that unenrolled students receive 403 Forbidden when requesting classroom data."""
    admin_token = helper_get_admin_token(app_client)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, _ = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=5000.0
    )

    res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=student_headers)
    assert res.status_code == 403
    assert "not enrolled" in get_error_message(res).lower()


def test_enrolled_student_accesses_classroom_with_video_urls(app_client: TestClient, db):
    """Test that actively enrolled students receive classroom curriculum and video URLs."""
    admin_token = helper_get_admin_token(app_client)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, lesson_ids = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=0.0, num_lessons=2
    )

    # Enroll
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)
    assert enroll_res.status_code == 201

    # Access classroom
    class_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=student_headers)
    assert class_res.status_code == 200
    class_data = class_res.json()
    assert class_data["course_id"] == course_id
    assert class_data["total_lessons"] == 2
    assert class_data["completed_lessons"] == 0
    assert len(class_data["sections"]) == 1

    lessons = class_data["sections"][0]["lessons"]
    assert len(lessons) == 2
    # Both lessons must have video_url exposed for enrolled students
    for l in lessons:
        assert l["video_url"] is not None
        assert "cdn.example.com" in l["video_url"]
        assert l["is_completed"] is False


def test_admin_and_assigned_instructor_bypass_classroom_enrollment(app_client: TestClient, db):
    """Test that Admin and assigned Instructor bypass enrollment check for classroom view."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    inst_token, instructor = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    other_inst_token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    other_inst_headers = {"Authorization": f"Bearer {other_inst_token}"}

    course_id, course_slug, _ = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=10000.0
    )

    # 1. Admin accesses classroom directly without enrollment -> 200 OK
    admin_class_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=admin_headers)
    assert admin_class_res.status_code == 200

    # 2. Unassigned instructor accesses classroom -> 403 Forbidden
    unassigned_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=inst_headers)
    assert unassigned_res.status_code == 403

    # 3. Assign instructor to course
    assign_res = app_client.post(
        f"/api/v1/admin/courses/{course_id}/instructors",
        headers=admin_headers,
        json={"instructor_id": instructor.id, "can_edit_curriculum": True},
    )
    assert assign_res.status_code == 201

    # 4. Now assigned instructor accesses classroom -> 200 OK
    assigned_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=inst_headers)
    assert assigned_res.status_code == 200

    # 5. Other unassigned instructor still blocked
    assert app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=other_inst_headers).status_code == 403


def test_playback_progress_heartbeat_updates_watched_seconds_and_last_lesson(app_client: TestClient, db):
    """Test video playback progress heartbeat updates watched_seconds and enrollment's last_lesson_id."""
    admin_token = helper_get_admin_token(app_client)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, lesson_ids = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=0.0, num_lessons=2
    )

    # Enroll
    app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)

    # Send progress update: 145 seconds on lesson 1
    prog_res = app_client.post(
        "/api/v1/learning/progress",
        headers=student_headers,
        json={"lesson_id": lesson_ids[0], "watched_seconds": 145},
    )
    assert prog_res.status_code == 200
    prog_data = prog_res.json()
    assert prog_data["lesson_id"] == lesson_ids[0]
    assert prog_data["watched_seconds"] == 145
    assert prog_data["is_completed"] is False

    # Verify classroom view shows updated watched_seconds and last_lesson_id
    class_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=student_headers)
    assert class_res.status_code == 200
    class_data = class_res.json()
    assert class_data["last_lesson_id"] == lesson_ids[0]
    first_lesson = class_data["sections"][0]["lessons"][0]
    assert first_lesson["watched_seconds"] == 145


def test_lesson_completion_and_dynamic_progress_recalculation(app_client: TestClient, db):
    """Test lesson completion toggling dynamically recalculates progress_percent and triggers auto-completion at 100%."""
    admin_token = helper_get_admin_token(app_client)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, lesson_ids = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=0.0, num_lessons=2
    )

    # Enroll
    app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)

    # Complete lesson 1 of 2 -> Expect 50.0% progress, status='active'
    comp1_res = app_client.post(
        f"/api/v1/learning/lessons/{lesson_ids[0]}/complete",
        headers=student_headers,
        json={"is_completed": True},
    )
    assert comp1_res.status_code == 200
    comp1_data = comp1_res.json()
    assert comp1_data["is_completed"] is True
    assert comp1_data["progress_percent"] == 50.0
    assert comp1_data["enrollment_status"] == "active"

    # Complete lesson 2 of 2 -> Expect 100.0% progress, status automatically becomes 'completed'
    comp2_res = app_client.post(
        f"/api/v1/learning/lessons/{lesson_ids[1]}/complete",
        headers=student_headers,
        json={"is_completed": True},
    )
    assert comp2_res.status_code == 200
    comp2_data = comp2_res.json()
    assert comp2_data["is_completed"] is True
    assert comp2_data["progress_percent"] == 100.0
    assert comp2_data["enrollment_status"] == "completed"

    # Verify student portal listing shows completed course
    my_courses_res = app_client.get("/api/v1/student/enrollments", headers=student_headers)
    assert my_courses_res.status_code == 200
    enrolled_items = my_courses_res.json()["items"]
    matched = [e for e in enrolled_items if e["course_id"] == course_id]
    assert len(matched) == 1
    assert matched[0]["status"] == "completed"
    assert matched[0]["progress_percent"] == 100.0

    # Unmark lesson 2 as complete -> Progress drops to 50.0% and status reverts to 'active'
    uncomp_res = app_client.post(
        f"/api/v1/learning/lessons/{lesson_ids[1]}/complete",
        headers=student_headers,
        json={"is_completed": False},
    )
    assert uncomp_res.status_code == 200
    uncomp_data = uncomp_res.json()
    assert uncomp_data["is_completed"] is False
    assert uncomp_data["progress_percent"] == 50.0
    assert uncomp_data["enrollment_status"] == "active"


def test_admin_revocation_immediately_cuts_classroom_access(app_client: TestClient, db):
    """Test that Admin revoking an enrollment immediately terminates classroom and video access (403 Forbidden)."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, course_slug, lesson_ids = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=0.0
    )

    # 1. Student enrolls
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course_id}", headers=student_headers)
    enroll_id = enroll_res.json()["id"]

    # 2. Access classroom while active -> 200 OK
    assert app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=student_headers).status_code == 200

    # 3. Admin revokes enrollment
    revoke_res = app_client.patch(
        f"/api/v1/admin/enrollments/{enroll_id}/status",
        headers=admin_headers,
        json={"status": "revoked", "reason": "Academic dishonesty or terms violation"},
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json()["status"] == "revoked"

    # 4. Immediate access cut: Student calls classroom -> 403 Forbidden
    blocked_res = app_client.get(f"/api/v1/learning/courses/{course_slug}/classroom", headers=student_headers)
    assert blocked_res.status_code == 403
    assert "revoked" in get_error_message(blocked_res).lower()

    # 5. Student attempting progress update also blocked -> 403 Forbidden
    blocked_prog = app_client.post(
        "/api/v1/learning/progress",
        headers=student_headers,
        json={"lesson_id": lesson_ids[0], "watched_seconds": 200},
    )
    assert blocked_prog.status_code == 403


def test_lesson_materials_access_control(app_client: TestClient, db):
    """Test downloadable materials access control: preview lesson vs non-preview gated to active students."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # Course with 2 lessons: lesson 1 is preview, lesson 2 is non-preview
    course_id, course_slug, lesson_ids = helper_create_published_course_with_lessons(
        app_client, db, admin_token, price_bdt=8000.0, num_lessons=2
    )

    # Admin attaches materials to both lessons
    mat1_res = app_client.post(
        f"/api/v1/learning/lessons/{lesson_ids[0]}/materials",
        headers=admin_headers,
        json={
            "title": "Preview Slide Deck PDF",
            "file_path": "/uploads/materials/preview_deck.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 2048576,
        },
    )
    assert mat1_res.status_code == 201

    mat2_res = app_client.post(
        f"/api/v1/learning/lessons/{lesson_ids[1]}/materials",
        headers=admin_headers,
        json={
            "title": "Module 1 Source Code ZIP",
            "file_path": "/uploads/materials/source_code.zip",
            "mime_type": "application/zip",
            "file_size_bytes": 10485760,
        },
    )
    assert mat2_res.status_code == 201

    # Student is NOT enrolled yet.
    # Preview lesson materials: accessible without enrollment
    mat1_view = app_client.get(f"/api/v1/learning/lessons/{lesson_ids[0]}/materials", headers=student_headers)
    assert mat1_view.status_code == 200
    assert len(mat1_view.json()) == 1

    # Non-preview lesson materials: unenrolled student blocked (403 Forbidden)
    mat2_view = app_client.get(f"/api/v1/learning/lessons/{lesson_ids[1]}/materials", headers=student_headers)
    assert mat2_view.status_code == 403

    # Now Admin grants enrollment
    app_client.post(
        "/api/v1/admin/enrollments",
        headers=admin_headers,
        json={"student_id": student.id, "course_id": course_id, "access_source": "admin_grant"},
    )

    # Now enrolled student can access non-preview materials
    mat2_view_after = app_client.get(f"/api/v1/learning/lessons/{lesson_ids[1]}/materials", headers=student_headers)
    assert mat2_view_after.status_code == 200
    assert len(mat2_view_after.json()) == 1
    assert mat2_view_after.json()[0]["title"] == "Module 1 Source Code ZIP"
