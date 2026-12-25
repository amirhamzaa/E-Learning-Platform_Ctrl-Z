"""Comprehensive test suite for Phase 3 Course & Curriculum Management System.

Covers:
1. Category Management (Admin authority, uniqueness, deletion protection when courses attached)
2. Course Creation & Metadata (Admin authority, slug generation, duplicate slug protection, student/instructor blocked)
3. Instructor Assignment & Immediate Revocation (Access control, immediate revocation cutting access, content preservation)
4. Curriculum Management (Sections, lessons, reordering, cross-course IDOR protection)
5. Content Moderation & Approval Workflow (Draft -> Pending Review -> Approved/Rejected with mandatory feedback)
6. Content Versioning & Live Isolation (Live approved lesson stays untouched while instructor edits await Admin review)
7. Publishing Gating & Student Catalog Visibility (>=1 approved section/lesson required to publish, public visibility rules)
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
    ContentRevision,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseLevel,
    CourseSection,
    LessonType,
    PublishStatus,
)
from app.models.user import TokenType, User, UserProfile, UserRole, UserStatus, UserToken


@pytest.fixture(scope="module")
def app_client():
    """Module-scoped FastAPI test client."""
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db():
    """Function-scoped database session ensuring fresh snapshots per test in MySQL."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def unique_str(prefix: str = "item") -> str:
    """Generate collision-free test string."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def helper_create_and_login_user(app_client: TestClient, db, role: UserRole) -> tuple[str, User]:
    """Helper to create and login a user of specified role."""
    email = f"{unique_str(role.value)}@example.com"
    app_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Test {role.value.capitalize()}",
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    app_client.post("/api/v1/auth/verify-email", json={"email": email, "code": token.token_code})

    if role != UserRole.STUDENT:
        db.rollback()
        db.refresh(user)
        user.role = role
        db.commit()
        db.refresh(user)

    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    access_token = login_res.json()["access_token"]
    return access_token, user


def helper_get_admin_token(app_client: TestClient) -> str:
    """Login using the seeded administrator credentials."""
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    assert login_res.status_code == 200, "Admin login must succeed"
    return login_res.json()["access_token"]


def get_error_message(response) -> str:
    """Extract error message from standardized JSON envelope or FastAPI detail."""
    data = response.json()
    if isinstance(data, dict):
        if "error" in data and isinstance(data["error"], dict) and "message" in data["error"]:
            return data["error"]["message"].lower()
        if "detail" in data and isinstance(data["detail"], str):
            return data["detail"].lower()
    return str(data).lower()


# ============================================================================
# 1. Category Management Tests
# ============================================================================

def test_admin_category_lifecycle_and_deletion_protection(app_client: TestClient, db):
    """Test category creation, duplicate slug check, and deletion protection when courses exist."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    cat_name = unique_str("WebDev")
    create_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": cat_name, "description": "Web Development category"},
    )
    assert create_res.status_code == 201
    cat_data = create_res.json()
    cat_id = cat_data["id"]
    cat_slug = cat_data["slug"]
    assert cat_data["name"] == cat_name

    # Duplicate name should fail with 400
    dup_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": cat_name},
    )
    assert dup_res.status_code == 400

    # Public list must include active category
    pub_cats_res = app_client.get("/api/v1/courses/categories")
    assert pub_cats_res.status_code == 200
    assert any(c["id"] == cat_id for c in pub_cats_res.json())

    # Create a course referencing this category
    course_title = unique_str("MERN Stack")
    course_res = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={
            "category_id": cat_id,
            "title": course_title,
            "price_bdt": 12000.0,
            "level": "intermediate",
        },
    )
    assert course_res.status_code == 201
    course_id = course_res.json()["id"]

    # Deleting category now MUST be blocked because a course is assigned to it
    del_blocked_res = app_client.delete(f"/api/v1/admin/categories/{cat_id}", headers=admin_headers)
    assert del_blocked_res.status_code == 400
    assert "cannot delete category" in get_error_message(del_blocked_res)

    # Empty category can be deleted successfully
    empty_cat = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("EmptyCat")},
    ).json()
    del_ok_res = app_client.delete(f"/api/v1/admin/categories/{empty_cat['id']}", headers=admin_headers)
    assert del_ok_res.status_code == 200


# ============================================================================
# 2. Course Creation, Slug Generation & Role Restrictions
# ============================================================================

def test_course_creation_role_restrictions_and_slugs(app_client: TestClient, db):
    """Students and Instructors cannot create courses; Admins create with automatic unique slug."""
    admin_token = helper_get_admin_token(app_client)
    inst_token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Setup active category
    cat_res = app_client.post(
        "/api/v1/admin/categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": unique_str("Design")},
    )
    cat_id = cat_res.json()["id"]

    unique_title = f"UI UX Masterclass {uuid.uuid4().hex[:6]}"
    payload = {
        "category_id": cat_id,
        "title": unique_title,
        "price_bdt": 9500.0,
        "level": "beginner",
    }

    # Student blocked -> 403
    s_res = app_client.post(
        "/api/v1/admin/courses",
        headers={"Authorization": f"Bearer {student_token}"},
        json=payload,
    )
    assert s_res.status_code == 403

    # Instructor blocked from admin course creation -> 403
    i_res = app_client.post(
        "/api/v1/admin/courses",
        headers={"Authorization": f"Bearer {inst_token}"},
        json=payload,
    )
    assert i_res.status_code == 403

    # Admin creates course -> 201 with unique base slug
    a_res1 = app_client.post(
        "/api/v1/admin/courses",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=payload,
    )
    assert a_res1.status_code == 201
    base_slug = a_res1.json()["slug"]

    # Admin creates second course with same title -> unique collision-free slug base_slug-2
    a_res2 = app_client.post(
        "/api/v1/admin/courses",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=payload,
    )
    assert a_res2.status_code == 201
    assert a_res2.json()["slug"] == f"{base_slug}-2"


# ============================================================================
# 3. Instructor Assignment & Immediate Revocation
# ============================================================================

def test_instructor_assignment_and_immediate_revocation(app_client: TestClient, db):
    """Test that instructor access depends on active assignment, and revocation immediately cuts access."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    inst_token, instructor = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Setup category & course
    cat_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("DevOps")},
    )
    cat_id = cat_res.json()["id"]

    course_res = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat_id, "title": unique_str("Docker & K8s"), "price_bdt": 8000.0},
    )
    course_id = course_res.json()["id"]

    # Before assignment: instructor workspace for this course must return 403
    before_res = app_client.get(f"/api/v1/instructor/courses/{course_id}", headers=inst_headers)
    assert before_res.status_code == 403
    assert "not an assigned instructor" in get_error_message(before_res)

    # Admin assigns instructor to course
    assign_res = app_client.post(
        f"/api/v1/admin/courses/{course_id}/instructors",
        headers=admin_headers,
        json={"instructor_id": instructor.id, "can_edit_curriculum": True},
    )
    assert assign_res.status_code == 201
    assert assign_res.json()["is_active"] is True

    # Now instructor has access
    after_res = app_client.get(f"/api/v1/instructor/courses/{course_id}", headers=inst_headers)
    assert after_res.status_code == 200
    assert after_res.json()["id"] == course_id

    # Instructor creates a section while assigned
    sec_res = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=inst_headers,
        json={"title": "Introduction to Containers", "sort_order": 1},
    )
    assert sec_res.status_code == 201
    section_id = sec_res.json()["id"]

    # Admin revokes instructor assignment
    revoke_res = app_client.delete(
        f"/api/v1/admin/courses/{course_id}/instructors/{instructor.id}",
        headers=admin_headers,
    )
    assert revoke_res.status_code == 200

    # Immediately, instructor access is cut -> 403 Forbidden
    cut_res = app_client.get(f"/api/v1/instructor/courses/{course_id}", headers=inst_headers)
    assert cut_res.status_code == 403

    # Instructor attempting to add lesson to previously created section is BLOCKED -> 403
    lesson_blocked = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections/{section_id}/lessons",
        headers=inst_headers,
        json={"title": "Container Architecture", "lesson_type": "video"},
    )
    assert lesson_blocked.status_code == 403

    # Course content remains preserved in DB
    db.rollback()
    preserved_sec = db.query(CourseSection).filter(CourseSection.id == section_id).first()
    assert preserved_sec is not None
    assert preserved_sec.title == "Introduction to Containers"


# ============================================================================
# 4. Curriculum Builder & Cross-Course IDOR Protection
# ============================================================================

def test_curriculum_crud_and_cross_course_protection(app_client: TestClient, db):
    """Test section/lesson creation, reordering, and cross-course IDOR prevention."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    inst_token, instructor = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Setup 2 courses, instructor assigned ONLY to Course 1
    cat_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("Data")},
    )
    cat_id = cat_res.json()["id"]

    c1 = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat_id, "title": unique_str("Python Data Science"), "price_bdt": 10000.0},
    ).json()["id"]

    c2 = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat_id, "title": unique_str("Machine Learning Ops"), "price_bdt": 15000.0},
    ).json()["id"]

    # Assign instructor to c1 only
    app_client.post(
        f"/api/v1/admin/courses/{c1}/instructors",
        headers=admin_headers,
        json={"instructor_id": instructor.id},
    )

    # Instructor creates Section A in c1
    sec_a = app_client.post(
        f"/api/v1/instructor/courses/{c1}/sections",
        headers=inst_headers,
        json={"title": "NumPy & Pandas Basics", "sort_order": 1},
    ).json()
    sec_a_id = sec_a["id"]

    # Instructor creates Lesson 1 and Lesson 2 in Section A
    l1 = app_client.post(
        f"/api/v1/instructor/courses/{c1}/sections/{sec_a_id}/lessons",
        headers=inst_headers,
        json={"title": "Arrays & Vectorization", "sort_order": 1, "lesson_type": "video"},
    ).json()

    l2 = app_client.post(
        f"/api/v1/instructor/courses/{c1}/sections/{sec_a_id}/lessons",
        headers=inst_headers,
        json={"title": "DataFrames & Series", "sort_order": 2, "lesson_type": "video"},
    ).json()

    # Reorder lessons
    reorder_res = app_client.post(
        f"/api/v1/instructor/sections/{sec_a_id}/lessons/reorder?course_id={c1}",
        headers=inst_headers,
        json={"items": [{"lesson_id": l1["id"], "sort_order": 2}, {"lesson_id": l2["id"], "sort_order": 1}]},
    )
    assert reorder_res.status_code == 200

    # Cross-Course IDOR Attempt:
    # Try adding a lesson to sec_a_id but claiming it belongs to Course c2 (where instructor is not assigned) -> 403
    idor_res1 = app_client.post(
        f"/api/v1/instructor/courses/{c2}/sections/{sec_a_id}/lessons",
        headers=inst_headers,
        json={"title": "Hacked Lesson", "lesson_type": "video"},
    )
    assert idor_res1.status_code == 403

    # Admin creates section in c2
    sec_c2 = app_client.post(
        f"/api/v1/instructor/courses/{c2}/sections",
        headers=admin_headers,
        json={"title": "ML Pipelines", "sort_order": 1},
    ).json()

    # Instructor tries to add lesson to sec_c2 in course c1 (mismatch) -> 404
    idor_res2 = app_client.post(
        f"/api/v1/instructor/courses/{c1}/sections/{sec_c2['id']}/lessons",
        headers=inst_headers,
        json={"title": "Mismatched Lesson", "lesson_type": "video"},
    )
    assert idor_res2.status_code == 404


# ============================================================================
# 5. Content Moderation & Approval Workflow
# ============================================================================

def test_content_moderation_approval_and_rejection_workflow(app_client: TestClient, db):
    """Test Draft -> Pending Review -> Reject (with mandatory feedback) -> Resubmit -> Approve."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    inst_token, instructor = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    cat_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("FullStack")},
    )
    cat_id = cat_res.json()["id"]

    course = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat_id, "title": unique_str("React Deep Dive"), "price_bdt": 9000.0},
    ).json()
    course_id = course["id"]

    app_client.post(
        f"/api/v1/admin/courses/{course_id}/instructors",
        headers=admin_headers,
        json={"instructor_id": instructor.id},
    )

    sec = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=inst_headers,
        json={"title": "React 19 Server Components"},
    ).json()

    lesson = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections/{sec['id']}/lessons",
        headers=inst_headers,
        json={"title": "Server Actions Tutorial", "lesson_type": "video", "is_preview": True},
    ).json()
    lesson_id = lesson["id"]
    assert lesson["approval_status"] == "draft"

    # Instructor submits lesson for review
    submit_res = app_client.post(
        f"/api/v1/instructor/lessons/{lesson_id}/submit",
        headers=inst_headers,
        json={"notes": "Please review Server Actions demo."},
    )
    assert submit_res.status_code == 200
    rev_id = submit_res.json()["id"]
    assert submit_res.json()["status"] == "pending_review"

    # Instructor self-approval is BLOCKED -> 403 Forbidden
    self_appr = app_client.post(
        f"/api/v1/admin/content-reviews/{rev_id}",
        headers=inst_headers,
        json={"action": "approve"},
    )
    assert self_appr.status_code == 403

    # Admin rejects WITHOUT mandatory feedback -> 422/400 validation error
    rej_no_fb = app_client.post(
        f"/api/v1/admin/content-reviews/{rev_id}",
        headers=admin_headers,
        json={"action": "reject", "feedback": ""},
    )
    assert rej_no_fb.status_code in (400, 422)

    # Admin rejects with feedback
    rej_ok = app_client.post(
        f"/api/v1/admin/content-reviews/{rev_id}",
        headers=admin_headers,
        json={"action": "reject", "feedback": "Please add code snippets and prerequisites."},
    )
    assert rej_ok.status_code == 200
    assert rej_ok.json()["status"] == "rejected"
    assert "code snippets" in rej_ok.json()["review_feedback"]

    # Instructor updates lesson and resubmits
    app_client.put(
        f"/api/v1/instructor/lessons/{lesson_id}",
        headers=inst_headers,
        json={"description": "Updated with complete code snippets and prerequisites."},
    )
    resubmit_res = app_client.post(
        f"/api/v1/instructor/lessons/{lesson_id}/submit",
        headers=inst_headers,
        json={"notes": "Updated with requested code snippets."},
    )
    new_rev_id = resubmit_res.json()["id"]

    # Admin approves
    appr_res = app_client.post(
        f"/api/v1/admin/content-reviews/{new_rev_id}",
        headers=admin_headers,
        json={"action": "approve", "feedback": "Looks great! Approved."},
    )
    assert appr_res.status_code == 200
    assert appr_res.json()["status"] == "approved"

    # Verify lesson is now APPROVED in DB
    db.rollback()
    updated_lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id).first()
    assert updated_lesson.approval_status == ApprovalStatus.APPROVED
    assert updated_lesson.publish_status == PublishStatus.PUBLISHED


# ============================================================================
# 6. Content Versioning & Live Isolation Tests
# ============================================================================

def test_live_lesson_version_isolation(app_client: TestClient, db):
    """When an instructor edits an approved/published lesson, the live version stays untouched."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    inst_token, instructor = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    cat_res = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("Cloud")},
    )
    cat_id = cat_res.json()["id"]

    course = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat_id, "title": unique_str("AWS Solutions"), "price_bdt": 11000.0},
    ).json()
    course_id = course["id"]

    app_client.post(
        f"/api/v1/admin/courses/{course_id}/instructors",
        headers=admin_headers,
        json={"instructor_id": instructor.id},
    )

    # Create & approve section
    sec = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=inst_headers,
        json={"title": "VPC & Networking"},
    ).json()
    s_rev = app_client.post(f"/api/v1/instructor/sections/{sec['id']}/submit", headers=inst_headers, json={}).json()
    app_client.post(f"/api/v1/admin/content-reviews/{s_rev['id']}", headers=admin_headers, json={"action": "approve"})

    # Create & approve lesson
    lesson = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections/{sec['id']}/lessons",
        headers=inst_headers,
        json={"title": "Original Approved Title", "is_preview": True},
    ).json()
    lesson_id = lesson["id"]
    l_rev = app_client.post(f"/api/v1/instructor/lessons/{lesson_id}/submit", headers=inst_headers, json={}).json()
    app_client.post(f"/api/v1/admin/content-reviews/{l_rev['id']}", headers=admin_headers, json={"action": "approve"})

    # Publish course
    pub_res = app_client.post(f"/api/v1/admin/courses/{course_id}/publish", headers=admin_headers)
    assert pub_res.status_code == 200

    # Public catalog check: lesson has "Original Approved Title"
    detail_pub = app_client.get(f"/api/v1/courses/{course['slug']}")
    assert detail_pub.status_code == 200
    assert detail_pub.json()["sections"][0]["lessons"][0]["title"] == "Original Approved Title"

    # Instructor edits the live lesson
    edit_res = app_client.put(
        f"/api/v1/instructor/lessons/{lesson_id}",
        headers=inst_headers,
        json={"title": "Draft New Title - Under Review"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["revision_created"] is True

    # Live lesson visible to students MUST STILL be "Original Approved Title"
    detail_pub_after = app_client.get(f"/api/v1/courses/{course['slug']}")
    assert detail_pub_after.status_code == 200
    assert detail_pub_after.json()["sections"][0]["lessons"][0]["title"] == "Original Approved Title"

    # Revision is pending in moderation queue
    queue_res = app_client.get(f"/api/v1/admin/content-reviews?course_id={course_id}", headers=admin_headers)
    rev_items = queue_res.json()["items"]
    assert any(r["title"] == "Draft New Title - Under Review" and r["status"] == "pending_review" for r in rev_items)


# ============================================================================
# 7. Publishing Gating & Student Catalog Visibility
# ============================================================================

def test_course_publishing_gating_and_student_catalog(app_client: TestClient, db):
    """Course publication is blocked if no approved section/lesson exists. Once published, students see it."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    cat = app_client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("Security")},
    ).json()

    course = app_client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={"category_id": cat["id"], "title": unique_str("Ethical Hacking"), "price_bdt": 14000.0},
    ).json()
    course_id = course["id"]
    slug = course["slug"]

    # 1. Publication attempt on empty course MUST BE BLOCKED -> 400
    pub_fail = app_client.post(f"/api/v1/admin/courses/{course_id}/publish", headers=admin_headers)
    assert pub_fail.status_code == 400
    assert "requires at least 1 approved section and 1 approved lesson" in get_error_message(pub_fail)

    # Public catalog check: course must NOT be visible
    cat_list = app_client.get("/api/v1/courses")
    assert not any(c["slug"] == slug for c in cat_list.json()["items"])
    detail_fail = app_client.get(f"/api/v1/courses/{slug}")
    assert detail_fail.status_code == 404

    # 2. Add and approve section & lesson
    sec = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=admin_headers,
        json={"title": "Network Reconnaissance"},
    ).json()
    s_rev = app_client.post(f"/api/v1/instructor/sections/{sec['id']}/submit", headers=admin_headers, json={}).json()
    app_client.post(f"/api/v1/admin/content-reviews/{s_rev['id']}", headers=admin_headers, json={"action": "approve"})

    les = app_client.post(
        f"/api/v1/instructor/courses/{course_id}/sections/{sec['id']}/lessons",
        headers=admin_headers,
        json={"title": "Nmap & Port Scanning", "video_url": "https://video.internal/secret", "is_preview": False},
    ).json()
    l_rev = app_client.post(f"/api/v1/instructor/lessons/{les['id']}/submit", headers=admin_headers, json={}).json()
    app_client.post(f"/api/v1/admin/content-reviews/{l_rev['id']}", headers=admin_headers, json={"action": "approve"})

    # 3. Now publish succeeds
    pub_ok = app_client.post(f"/api/v1/admin/courses/{course_id}/publish", headers=admin_headers)
    assert pub_ok.status_code == 200
    assert pub_ok.json()["publish_status"] == "published"

    # Public catalog check: course IS NOW visible!
    cat_list_after = app_client.get("/api/v1/courses")
    assert any(c["slug"] == slug for c in cat_list_after.json()["items"])

    # Detail check: non-preview video_url is omitted/redacted (None)
    detail_ok = app_client.get(f"/api/v1/courses/{slug}")
    assert detail_ok.status_code == 200
    lesson_data = detail_ok.json()["sections"][0]["lessons"][0]
    assert lesson_data["title"] == "Nmap & Port Scanning"
    assert lesson_data["video_url"] is None  # Redacted for security

    # 4. Unpublish immediately hides it
    unpub = app_client.post(f"/api/v1/admin/courses/{course_id}/unpublish", headers=admin_headers)
    assert unpub.status_code == 200
    assert app_client.get(f"/api/v1/courses/{slug}").status_code == 404
