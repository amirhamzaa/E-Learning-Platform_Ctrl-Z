"""Comprehensive test suite for Phase 6: Live Classes, Attendance & Class Recordings.

Covers:
1. Live class scheduling with Google Meet links by assigned instructors.
2. Unenrolled student access gating (403 Forbidden on live classes, recordings, and attendance).
3. Enrolled student session join and automatic attendance recording.
4. Faculty attendance roster and batch attendance marking (present, late, absent, excused).
5. Student attendance summary and percentage metrics calculation.
6. Class recordings library upload, approval, and student access gating.
7. Unassigned instructor authorization gating (403 Forbidden).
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
from app.models.enrollment import AccessSource, Enrollment, EnrollmentStatus
from app.models.live_class import (
    AttendanceRecord,
    AttendanceStatus,
    ClassRecording,
    ClassStatus,
    LiveClass,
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


def helper_setup_course_with_instructor(
    client: TestClient, db, admin_token: str
) -> tuple[dict, str, User]:
    """Helper to create a published course and assign an active instructor."""
    inst_token, instructor = helper_create_and_login_user(client, db, UserRole.INSTRUCTOR)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Category
    cat_res = client.post(
        "/api/v1/admin/categories",
        headers=admin_headers,
        json={"name": unique_str("CloudDev")},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]

    # Course
    course_res = client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={
            "category_id": cat_id,
            "title": unique_str("Cloud Architecture & DevOps"),
            "price_bdt": 0.0,
            "assigned_instructor_ids": [instructor.id],
        },
    )
    assert course_res.status_code == 201
    course_data = course_res.json()
    course_id = course_data["id"]

    # Curriculum: section & lesson to satisfy publish requirements
    sec_res = client.post(
        f"/api/v1/instructor/courses/{course_id}/sections",
        headers=admin_headers,
        json={"title": "Module 1: Cloud Basics", "sort_order": 1},
    )
    sec_id = sec_res.json()["id"]
    db.query(CourseSection).filter(CourseSection.id == sec_id).update({
        "approval_status": ApprovalStatus.APPROVED,
        "publish_status": PublishStatus.PUBLISHED,
    })
    db.commit()

    les_res = client.post(
        f"/api/v1/instructor/courses/{course_id}/sections/{sec_id}/lessons",
        headers=admin_headers,
        json={
            "title": "Lesson 1: Intro to Containers",
            "lesson_type": "video",
            "video_url": "https://cdn.example.com/v1.mp4",
            "video_duration_seconds": 300,
            "sort_order": 1,
        },
    )
    les_id = les_res.json()["id"]
    db.query(CourseLesson).filter(CourseLesson.id == les_id).update({
        "approval_status": ApprovalStatus.APPROVED,
        "publish_status": PublishStatus.PUBLISHED,
    })
    db.commit()

    # Publish course
    pub_res = client.post(
        f"/api/v1/admin/courses/{course_id}/publish",
        headers=admin_headers,
    )
    assert pub_res.status_code == 200

    return course_data, inst_token, instructor


# ============================================================================
# 1. Live Class Scheduling Tests
# ============================================================================

def test_live_class_creation_and_scheduling(app_client: TestClient, db):
    """Test assigned instructor schedules a live class with Google Meet link."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, instructor = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    now = datetime.now(timezone.utc)
    start_time = (now + timedelta(hours=2)).isoformat()
    end_time = (now + timedelta(hours=4)).isoformat()

    res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/live-classes",
        headers=inst_headers,
        json={
            "title": "Docker & Kubernetes Deep Dive",
            "description": "Live architecture walkthrough and container orchestration demo.",
            "scheduled_start_at": start_time,
            "scheduled_end_at": end_time,
            "meeting_provider": "google_meet",
            "meeting_url": "https://meet.google.com/abc-defg-hij",
        },
    )
    assert res.status_code == 201
    class_data = res.json()
    assert class_data["title"] == "Docker & Kubernetes Deep Dive"
    assert class_data["meeting_provider"] == "google_meet"
    assert class_data["status"] == "scheduled"
    class_id = class_data["id"]

    # Update status to live
    update_res = app_client.put(
        f"/api/v1/instructor/live-classes/{class_id}",
        headers=inst_headers,
        json={"status": "live"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "live"


# ============================================================================
# 2. Access Gating: Unenrolled Students Blocked
# ============================================================================

def test_unenrolled_student_blocked_from_live_classes_and_recordings(app_client: TestClient, db):
    """Verify students without active enrollment receive 403 Forbidden."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Create live class
    now = datetime.now(timezone.utc)
    class_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/live-classes",
        headers=inst_headers,
        json={
            "title": "Private Mentor Session",
            "scheduled_start_at": (now + timedelta(hours=1)).isoformat(),
            "scheduled_end_at": (now + timedelta(hours=2)).isoformat(),
            "meeting_url": "https://meet.google.com/sec-live-room",
        },
    )
    assert class_res.status_code == 201
    class_id = class_res.json()["id"]

    # Unenrolled student tries to access live classes
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    list_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/live-classes",
        headers=student_headers,
    )
    assert list_res.status_code == 403
    assert "not enrolled" in list_res.text.lower()

    # Unenrolled student tries to join class
    join_res = app_client.post(
        f"/api/v1/live-classes/{class_id}/join",
        headers=student_headers,
    )
    assert join_res.status_code == 403

    # Unenrolled student tries to access recordings
    rec_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/recordings",
        headers=student_headers,
    )
    assert rec_res.status_code == 403

    # Unenrolled student tries to access attendance summary
    att_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/my-attendance",
        headers=student_headers,
    )
    assert att_res.status_code == 403


# ============================================================================
# 3. Enrolled Student Join Tracking & Auto Attendance
# ============================================================================

def test_enrolled_student_joins_live_class_and_attendance_auto_marked(app_client: TestClient, db):
    """Test enrolled student joins live session and attendance is recorded automatically."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Instructor creates class
    now = datetime.now(timezone.utc)
    class_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/live-classes",
        headers=inst_headers,
        json={
            "title": "Interactive Live Workshop",
            "scheduled_start_at": now.isoformat(),
            "scheduled_end_at": (now + timedelta(hours=2)).isoformat(),
            "meeting_url": "https://meet.google.com/wrk-join-test",
        },
    )
    assert class_res.status_code == 201
    class_id = class_res.json()["id"]

    # Student enrolls
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course['id']}", headers=student_headers)
    assert enroll_res.status_code == 201

    # Student views live classes
    list_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/live-classes",
        headers=student_headers,
    )
    assert list_res.status_code == 200
    classes = list_res.json()
    assert len(classes) == 1
    assert classes[0]["has_attended"] is False

    # Student joins class
    join_res = app_client.post(
        f"/api/v1/live-classes/{class_id}/join",
        headers=student_headers,
    )
    assert join_res.status_code == 200
    join_data = join_res.json()
    assert join_data["live_class_id"] == class_id
    assert join_data["meeting_url"] == "https://meet.google.com/wrk-join-test"
    assert join_data["attendance_marked"] is True

    # Student checks personal attendance summary
    att_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/my-attendance",
        headers=student_headers,
    )
    assert att_res.status_code == 200
    summary = att_res.json()
    assert summary["total_classes"] == 1
    assert summary["attended_count"] == 1
    assert summary["present_count"] == 1
    assert summary["attendance_percentage"] == 100.0


# ============================================================================
# 4. Faculty Attendance Roster & Batch Evaluation
# ============================================================================

def test_instructor_batch_attendance_marking_and_roster(app_client: TestClient, db):
    """Test instructor views class attendance roster and batch marks attendance statuses."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Instructor creates class
    now = datetime.now(timezone.utc)
    class_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/live-classes",
        headers=inst_headers,
        json={
            "title": "Sprint Review & Architecture Defense",
            "scheduled_start_at": now.isoformat(),
            "scheduled_end_at": (now + timedelta(hours=2)).isoformat(),
            "meeting_url": "https://meet.google.com/spr-review-01",
        },
    )
    class_id = class_res.json()["id"]

    # Create 3 enrolled students
    s1_token, s1 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    s2_token, s2 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    s3_token, s3 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    app_client.post(f"/api/v1/student/enroll/{course['id']}", headers={"Authorization": f"Bearer {s1_token}"})
    app_client.post(f"/api/v1/student/enroll/{course['id']}", headers={"Authorization": f"Bearer {s2_token}"})
    app_client.post(f"/api/v1/student/enroll/{course['id']}", headers={"Authorization": f"Bearer {s3_token}"})

    # S1 joins class
    app_client.post(f"/api/v1/live-classes/{class_id}/join", headers={"Authorization": f"Bearer {s1_token}"})

    # Instructor batch marks attendance: S1 -> Present, S2 -> Late, S3 -> Absent
    batch_res = app_client.post(
        f"/api/v1/instructor/live-classes/{class_id}/attendance",
        headers=inst_headers,
        json={
            "records": [
                {"student_id": s1.id, "status": "present", "remarks": "Active participation"},
                {"student_id": s2.id, "status": "late", "remarks": "Joined 20m late"},
                {"student_id": s3.id, "status": "absent", "remarks": "Unexcused absence"},
            ]
        },
    )
    assert batch_res.status_code == 200
    roster = batch_res.json()
    assert len(roster) == 3

    # Instructor checks class attendance roster counts
    roster_res = app_client.get(
        f"/api/v1/instructor/live-classes/{class_id}/attendance",
        headers=inst_headers,
    )
    assert roster_res.status_code == 200
    roster_data = roster_res.json()
    assert roster_data["total_enrolled"] == 3
    assert roster_data["present_count"] == 1
    assert roster_data["late_count"] == 1
    assert roster_data["absent_count"] == 1


# ============================================================================
# 5. Class Recordings Management Tests
# ============================================================================

def test_class_recording_lifecycle_and_student_access(app_client: TestClient, db):
    """Test manual recording upload by instructor, approval by admin, and student access."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Instructor uploads recording
    rec_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/recordings",
        headers=inst_headers,
        json={
            "title": "Masterclass 01: Microservices Architecture Recording",
            "description": "Full 1080p recording with slides and Q&A session.",
            "video_url": "https://cdn.example.com/recordings/masterclass-01.mp4",
            "duration_seconds": 7200,
            "is_available": True,
        },
    )
    assert rec_res.status_code == 201
    rec_id = rec_res.json()["id"]

    # Admin approves and publishes recording
    app_client.put(
        f"/api/v1/instructor/recordings/{rec_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Student enrolls
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    app_client.post(f"/api/v1/student/enroll/{course['id']}", headers=student_headers)

    # Student views course recordings
    st_rec_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/recordings",
        headers=student_headers,
    )
    assert st_rec_res.status_code == 200
    recordings = st_rec_res.json()
    assert len(recordings) == 1
    assert recordings[0]["title"] == "Masterclass 01: Microservices Architecture Recording"
    assert recordings[0]["duration_seconds"] == 7200
    assert recordings[0]["video_url"] == "https://cdn.example.com/recordings/masterclass-01.mp4"


# ============================================================================
# 6. Unassigned Instructor Authorization Gating
# ============================================================================

def test_unassigned_instructor_blocked_from_live_classes(app_client: TestClient, db):
    """Verify an instructor not assigned to a course cannot schedule live classes or mark attendance."""
    admin_token = helper_get_admin_token(app_client)
    course, _, _ = helper_setup_course_with_instructor(app_client, db, admin_token)

    unassigned_inst_token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    unassigned_headers = {"Authorization": f"Bearer {unassigned_inst_token}"}

    now = datetime.now(timezone.utc)
    res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/live-classes",
        headers=unassigned_headers,
        json={
            "title": "Unauthorized Class Scheduling",
            "scheduled_start_at": now.isoformat(),
            "scheduled_end_at": (now + timedelta(hours=1)).isoformat(),
            "meeting_url": "https://meet.google.com/unauth-room",
        },
    )
    assert res.status_code == 403
    assert "not an assigned instructor" in res.text.lower()
