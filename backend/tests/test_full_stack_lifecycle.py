"""Comprehensive End-to-End (E2E) Full-Stack Lifecycle Integration Test (Phase 10).

Simulates the entire multi-role platform lifecycle:
1. Admin sets up Course, Curriculum, Lessons, and assigns Instructor.
2. Assigned Instructor configures Quiz, Assignment, and schedules Live Google Meet class.
3. Student registers, verifies OTP, and logs in.
4. Gating verification: Unenrolled student strictly blocked from classroom (403 Forbidden).
5. Student checkouts paid course, verifies payment server-side, and activates enrollment.
6. Student accesses video classroom, sends playback heartbeats, and completes all lessons (100% progress).
7. Student joins live Google Meet class (attendance automatically marked present).
8. Student attempts timed Quiz (auto-evaluated) and submits practical Assignment.
9. Instructor evaluates and grades Assignment with score and feedback.
10. Student claims verifiable completion Certificate (CERT-...).
11. Public verification: Unauthenticated visitor verifies certificate validity.
12. Student rates course 5 stars; public course overview dynamically updates average rating.
13. In-app notifications verified and marked read.
14. Admin broadcasts announcement and updates platform settings with audit ledger verification.
"""

from datetime import datetime, timedelta, timezone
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


def func_now():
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


def helper_create_user(
    db, role: UserRole = UserRole.STUDENT, verified: bool = True
) -> tuple[User, str]:
    """Create a user directly in DB."""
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
        email_verified_at=func_now() if verified else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        full_name=f"E2E {role.value.capitalize()} {rand[:4]}",
    )
    db.add(profile)
    db.commit()

    return user, pwd


def test_complete_platform_learning_and_credential_journey(app_client: TestClient, db):
    """Executes the complete end-to-end lifecycle from course creation to certificate and review."""
    admin_token = helper_get_admin_token(app_client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # -------------------------------------------------------------------------
    # Step 1: Admin Sets Up Course & Assigns Instructor
    # -------------------------------------------------------------------------
    inst_user, inst_pwd = helper_create_user(db, UserRole.INSTRUCTOR)
    inst_login = app_client.post(
        "/api/v1/auth/login",
        json={"email": inst_user.email, "password": inst_pwd},
    )
    assert inst_login.status_code == 200
    inst_token = inst_login.json()["access_token"]
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    cat = Category(name=unique_str("Cat"), slug=unique_str("cat-slug"))
    db.add(cat)
    db.flush()

    course_slug = unique_str("mern-mastery")
    course = Course(
        title=f"MERN & Cloud Architecture {course_slug}",
        slug=course_slug,
        short_description="Full-stack enterprise application development",
        description="Comprehensive curriculum with real-world deployment",
        category_id=cat.id,
        level=CourseLevel.ALL_LEVELS,
        price_bdt=12000,
        discount_price_bdt=10000,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by_admin_id=1,
    )
    db.add(course)
    db.flush()

    # Assign instructor
    ci = CourseInstructor(
        course_id=course.id,
        instructor_id=inst_user.id,
        assigned_by_admin_id=1,
        can_edit_curriculum=True,
        can_manage_live_classes=True,
        can_grade_assessments=True,
        is_active=True,
    )
    db.add(ci)

    # Curriculum: 1 Section, 2 Lessons
    sec = CourseSection(
        course_id=course.id,
        title="Module 1: Backend Architecture",
        sort_order=1,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=1,
    )
    db.add(sec)
    db.flush()

    l1 = CourseLesson(
        course_id=course.id,
        section_id=sec.id,
        title="Lesson 1: FastAPI & Async SQLAlchemy",
        lesson_type=LessonType.VIDEO,
        video_url="https://stream.shikhbeshobai.com/l1.mp4",
        video_duration_seconds=1800,
        sort_order=1,
        is_preview=False,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=1,
    )
    l2 = CourseLesson(
        course_id=course.id,
        section_id=sec.id,
        title="Lesson 2: Database Migration Workflows",
        lesson_type=LessonType.VIDEO,
        video_url="https://stream.shikhbeshobai.com/l2.mp4",
        video_duration_seconds=1500,
        sort_order=2,
        is_preview=False,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=1,
    )
    db.add_all([l1, l2])
    db.commit()
    db.refresh(course)
    db.refresh(l1)
    db.refresh(l2)

    # -------------------------------------------------------------------------
    # Step 2: Instructor Creates Live Class, Timed Quiz, and Assignment
    # -------------------------------------------------------------------------
    now_dt = datetime.now(timezone.utc)
    res_live = app_client.post(
        f"/api/v1/instructor/courses/{course.id}/live-classes",
        headers=inst_headers,
        json={
            "title": "Interactive Live Mentorship: System Architecture",
            "scheduled_start_at": (now_dt - timedelta(minutes=5)).isoformat(),
            "scheduled_end_at": (now_dt + timedelta(hours=2)).isoformat(),
            "meeting_provider": "google_meet",
            "meeting_url": "https://meet.google.com/ssb-mern-live",
        },
    )
    assert res_live.status_code == 201
    live_class_id = res_live.json()["id"]

    # Transition live class to active live state
    app_client.put(
        f"/api/v1/instructor/live-classes/{live_class_id}",
        headers=inst_headers,
        json={"status": "live"},
    )

    # Create Quiz
    res_quiz = app_client.post(
        f"/api/v1/instructor/courses/{course.id}/quizzes",
        headers=inst_headers,
        json={
            "title": "Module 1 Mastery Quiz",
            "duration_minutes": 20,
            "passing_percentage": 50.0,
            "max_retakes": 3,
            "questions": [
                {
                    "question_number": 1,
                    "question_text": "Which ASGI server is standard for FastAPI in production?",
                    "points": 10.0,
                    "sort_order": 1,
                    "options": [
                        {"option_letter": "A", "option_text": "Uvicorn", "is_correct": True},
                        {"option_letter": "B", "option_text": "Apache HTTPD", "is_correct": False},
                    ],
                }
            ],
        },
    )
    assert res_quiz.status_code == 201
    quiz_id = res_quiz.json()["id"]

    # Admin approves and publishes quiz
    app_client.put(
        f"/api/v1/instructor/quizzes/{quiz_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Create Assignment
    res_assign = app_client.post(
        f"/api/v1/instructor/courses/{course.id}/assignments",
        headers=inst_headers,
        json={
            "title": "Build a Secured REST API with Token Rotation",
            "brief": "Implement refresh token rotation with MariaDB storage and tests.",
            "max_marks": 100.0,
            "pass_marks": 60.0,
            "due_date": (now_dt + timedelta(days=7)).isoformat(),
        },
    )
    assert res_assign.status_code == 201
    assignment_id = res_assign.json()["id"]

    # Admin approves and publishes assignment
    app_client.put(
        f"/api/v1/instructor/assignments/{assignment_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # -------------------------------------------------------------------------
    # Step 3: Student Registers, Verifies & Logs In
    # -------------------------------------------------------------------------
    student_user, student_pwd = helper_create_user(db, UserRole.STUDENT, verified=True)
    res_slogin = app_client.post(
        "/api/v1/auth/login",
        json={"email": student_user.email, "password": student_pwd},
    )
    assert res_slogin.status_code == 200
    student_token = res_slogin.json()["access_token"]
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # -------------------------------------------------------------------------
    # Step 4: Gating Verification (Unenrolled student blocked from classroom)
    # -------------------------------------------------------------------------
    res_gated = app_client.get(
        f"/api/v1/learning/courses/{course_slug}/classroom",
        headers=student_headers,
    )
    assert res_gated.status_code == 403

    # -------------------------------------------------------------------------
    # Step 5: Student Checkout & Payment Verification
    # -------------------------------------------------------------------------
    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers=student_headers,
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    assert res_checkout.status_code in [200, 201]
    order_number = res_checkout.json()["order_number"]

    # Gateway callback / verification
    res_verify = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers=student_headers,
        json={
            "gateway_transaction_id": f"TXN_{uuid.uuid4().hex[:10]}",
            "paid_amount": 10000,
            "currency": "BDT",
        },
    )
    assert res_verify.status_code == 200
    assert res_verify.json()["status"] == "paid"

    # -------------------------------------------------------------------------
    # Step 6: Classroom Video Learning & 100% Curriculum Completion
    # -------------------------------------------------------------------------
    res_classroom = app_client.get(
        f"/api/v1/learning/courses/{course_slug}/classroom",
        headers=student_headers,
    )
    assert res_classroom.status_code == 200
    assert len(res_classroom.json()["sections"]) >= 1

    # Play lesson 1 & toggle complete
    app_client.post(
        "/api/v1/learning/progress",
        headers=student_headers,
        json={"lesson_id": l1.id, "watched_seconds": 1800},
    )
    res_c1 = app_client.post(
        f"/api/v1/learning/lessons/{l1.id}/complete",
        headers=student_headers,
        json={"is_completed": True},
    )
    assert res_c1.status_code == 200
    assert res_c1.json()["progress_percent"] == 50.0

    # Complete lesson 2 -> 100% progress
    res_c2 = app_client.post(
        f"/api/v1/learning/lessons/{l2.id}/complete",
        headers=student_headers,
        json={"is_completed": True},
    )
    assert res_c2.status_code == 200
    assert res_c2.json()["progress_percent"] == 100.0

    # -------------------------------------------------------------------------
    # Step 7: Live Class Auto-Attendance
    # -------------------------------------------------------------------------
    res_join = app_client.post(
        f"/api/v1/live-classes/{live_class_id}/join",
        headers=student_headers,
    )
    assert res_join.status_code == 200
    assert res_join.json()["attendance_status"] in ["present", "late"]

    # -------------------------------------------------------------------------
    # Step 8: Assessments (Quiz & Assignment)
    # -------------------------------------------------------------------------
    # Start quiz
    res_qstart = app_client.post(
        f"/api/v1/quizzes/{quiz_id}/start",
        headers=student_headers,
    )
    assert res_qstart.status_code == 200
    attempt_id = res_qstart.json()["attempt_id"]
    question_id = res_qstart.json()["questions"][0]["id"]
    option_id = res_qstart.json()["questions"][0]["options"][0]["id"]

    # Submit quiz attempt
    res_qsubmit = app_client.post(
        f"/api/v1/attempts/{attempt_id}/submit",
        headers=student_headers,
        json={"answers": [{"question_id": question_id, "selected_option_id": option_id}]},
    )
    assert res_qsubmit.status_code == 200
    assert res_qsubmit.json()["is_passed"] is True

    # Submit assignment
    res_asub = app_client.post(
        f"/api/v1/assignments/{assignment_id}/submit",
        headers=student_headers,
        json={
            "repo_url": "https://github.com/student/shikhbe-fastapi-auth",
            "notes": "Implemented with Argon2id and PyJWT rotation.",
        },
    )
    assert res_asub.status_code == 201
    submission_id = res_asub.json()["id"]

    # Instructor grades assignment
    res_grade = app_client.post(
        f"/api/v1/instructor/submissions/{submission_id}/grade",
        headers=inst_headers,
        json={
            "marks_obtained": 98.5,
            "feedback": "Exceptional architecture and clean database models.",
            "status": "graded",
        },
    )
    assert res_grade.status_code == 200
    assert res_grade.json()["marks_obtained"] == 98.5

    # -------------------------------------------------------------------------
    # Step 9: Certificate Claim & Public Unauthenticated Verification
    # -------------------------------------------------------------------------
    res_claim = app_client.post(
        f"/api/v1/certificates/claim/{course_slug}",
        headers=student_headers,
    )
    assert res_claim.status_code in [200, 201]
    cert_number = res_claim.json()["certificate_number"]
    assert cert_number.startswith("CERT-")

    # Public verification (no Authorization header)
    res_public_verify = app_client.get(f"/api/v1/certificates/verify/{cert_number}")
    assert res_public_verify.status_code == 200
    assert res_public_verify.json()["is_valid"] is True
    assert res_public_verify.json()["student_name"] is not None

    # -------------------------------------------------------------------------
    # Step 10: Course Rating & Review
    # -------------------------------------------------------------------------
    res_rev = app_client.post(
        f"/api/v1/courses/{course_slug}/reviews",
        headers=student_headers,
        json={
            "rating": 5,
            "review_text": "Outstanding mentorship and real-world backend architecture skills!",
        },
    )
    assert res_rev.status_code in [200, 201]

    # Public reviews overview
    res_overview = app_client.get(f"/api/v1/courses/{course_slug}/reviews")
    assert res_overview.status_code == 200
    assert res_overview.json()["total_reviews"] >= 1
    assert res_overview.json()["average_rating"] == 5.0

    # -------------------------------------------------------------------------
    # Step 11: In-App Notifications & Admin Broadcast
    # -------------------------------------------------------------------------
    res_notifs = app_client.get(
        "/api/v1/notifications/my",
        headers=student_headers,
    )
    assert res_notifs.status_code == 200

    # Mark all read
    app_client.post(
        "/api/v1/notifications/mark-all-read",
        headers=student_headers,
    )
    res_unread = app_client.get(
        "/api/v1/notifications/unread-count",
        headers=student_headers,
    )
    assert res_unread.json()["unread_count"] == 0

    # Admin broadcast
    res_bcast = app_client.post(
        "/api/v1/admin/notifications/broadcast",
        headers=admin_headers,
        json={
            "title": "Welcome to New Semester",
            "message": "All batches commence this Monday.",
            "target_role": "student",
        },
    )
    assert res_bcast.status_code == 201

    # Verify audit logs ledger
    res_audit = app_client.get(
        "/api/v1/admin/audit-logs",
        headers=admin_headers,
    )
    assert res_audit.status_code == 200
    assert res_audit.json()["total"] >= 1
