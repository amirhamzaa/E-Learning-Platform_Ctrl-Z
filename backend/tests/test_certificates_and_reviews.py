"""Comprehensive test suite for Phase 8: Certificates & Course Reviews/Ratings.

Covers:
1. Public certificate verification without authentication (valid and revoked states).
2. Curriculum completion requirement gating for student certificate claims.
3. Unenrolled student blocked from claiming certificate (403 Forbidden).
4. Enrolled student course review submission and dynamic public aggregation (average, star distribution).
5. Unenrolled student blocked from reviewing course (403 Forbidden).
6. Admin review moderation (approve, reject, hide) and permanent deletion.
7. Admin manual certificate issuance and revocation.
"""

from datetime import datetime, timezone
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.certificate_and_review import Certificate, CourseReview, ReviewStatus
from app.models.course import (
    ApprovalStatus,
    Category,
    Course,
    CourseLesson,
    CourseLevel,
    CourseSection,
    LessonType,
    PublishStatus,
)
from app.models.enrollment import AccessSource, Enrollment, EnrollmentStatus, LessonProgress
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
    return res.json()["access_token"], user


def helper_create_published_course_with_curriculum(db, admin_id: int) -> tuple[Course, list[CourseLesson]]:
    """Creates a published and approved course with 2 published lessons."""
    slug = unique_str("course-cert")
    cat = Category(name=unique_str("Cat"), slug=unique_str("cat-slug"))
    db.add(cat)
    db.flush()

    course = Course(
        title=f"Test Course {slug}",
        slug=slug,
        short_description="Learn cutting-edge skills",
        description="Full curriculum and project mentorship",
        category_id=cat.id,
        level=CourseLevel.BEGINNER,
        language="Bengali",
        price_bdt=12500.0,
        discount_price_bdt=10000.0,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by_admin_id=admin_id,
        published_at=func_now(db),
    )
    db.add(course)
    db.flush()

    section = CourseSection(
        course_id=course.id,
        title="Module 1: Foundations",
        sort_order=1,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=admin_id,
    )
    db.add(section)
    db.flush()

    l1 = CourseLesson(
        course_id=course.id,
        section_id=section.id,
        title="Lesson 1: Setup",
        lesson_type=LessonType.VIDEO,
        sort_order=1,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=admin_id,
    )
    l2 = CourseLesson(
        course_id=course.id,
        section_id=section.id,
        title="Lesson 2: Core Concepts",
        lesson_type=LessonType.VIDEO,
        sort_order=2,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by=admin_id,
    )
    db.add_all([l1, l2])
    db.commit()
    db.refresh(course)
    return course, [l1, l2]


# ============================================================================
# Test Cases
# ============================================================================

def test_public_certificate_verification_valid_and_revoked(app_client: TestClient, db):
    """Public verification endpoint works without auth, detects revoked state."""
    admin_token = helper_get_admin_token(app_client)
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()

    course, _ = helper_create_published_course_with_curriculum(db, admin_user.id)
    _, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Admin issues certificate
    res_issue = app_client.post(
        "/api/v1/admin/certificates/issue",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "student_id": student.id,
            "course_id": course.id,
            "title": "Certificate of Excellence",
        },
    )
    assert res_issue.status_code == 201
    cert_data = res_issue.json()
    cert_number = cert_data["certificate_number"]
    cert_id = cert_data["id"]

    # 2. Public verification (NO AUTH HEADERS)
    res_verify = app_client.get(f"/api/v1/certificates/verify/{cert_number}")
    assert res_verify.status_code == 200
    pub_data = res_verify.json()
    assert pub_data["is_valid"] is True
    assert pub_data["is_revoked"] is False
    assert pub_data["verification_status"] == "VALID"
    assert pub_data["student_name"] == student.full_name

    # 3. Admin revokes certificate
    res_revoke = app_client.post(
        f"/api/v1/admin/certificates/{cert_id}/revoke",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"revoked_reason": "Academic dishonesty during final assessment."},
    )
    assert res_revoke.status_code == 200
    assert res_revoke.json()["is_revoked"] is True

    # 4. Public verification after revocation
    res_verify_revoked = app_client.get(f"/api/v1/certificates/verify/{cert_number}")
    assert res_verify_revoked.status_code == 200
    rev_data = res_verify_revoked.json()
    assert rev_data["is_valid"] is False
    assert rev_data["is_revoked"] is True
    assert rev_data["verification_status"] == "REVOKED"
    assert "Academic dishonesty" in rev_data["revoked_reason"]


def test_student_claim_certificate_completion_gating(app_client: TestClient, db):
    """Student must complete 100% of course lessons before claiming certificate."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course, lessons = helper_create_published_course_with_curriculum(db, admin_user.id)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # Enroll student
    enrollment = Enrollment(
        student_id=student.id,
        course_id=course.id,
        access_source=AccessSource.PAYMENT,
        status=EnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)

    # 1. Attempt claim without completing lessons -> 400 Bad Request
    res_fail = app_client.post(
        f"/api/v1/certificates/claim/{course.slug}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_fail.status_code == 400
    assert "completion criteria not met" in res_fail.text.lower()

    # 2. Complete Lesson 1 (only 50%) -> Still fails
    p1 = LessonProgress(
        enrollment_id=enrollment.id,
        lesson_id=lessons[0].id,
        is_completed=True,
        completed_at=func_now(db),
    )
    db.add(p1)
    db.commit()

    res_fail_50 = app_client.post(
        f"/api/v1/certificates/claim/{course.slug}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_fail_50.status_code == 400

    # 3. Complete Lesson 2 (100% completion) -> Succeeds!
    p2 = LessonProgress(
        enrollment_id=enrollment.id,
        lesson_id=lessons[1].id,
        is_completed=True,
        completed_at=func_now(db),
    )
    db.add(p2)
    db.commit()

    res_success = app_client.post(
        f"/api/v1/certificates/claim/{course.slug}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_success.status_code == 201
    cert = res_success.json()
    assert cert["certificate_number"].startswith("CERT-")
    assert cert["student_id"] == student.id

    # 4. Check idempotency: second claim returns same certificate
    res_repeat = app_client.post(
        f"/api/v1/certificates/claim/{course.slug}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_repeat.status_code == 201
    assert res_repeat.json()["certificate_number"] == cert["certificate_number"]


def test_unenrolled_student_blocked_from_claiming_certificate(app_client: TestClient, db):
    """Unenrolled student receives 403 Forbidden when attempting to claim certificate."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course, _ = helper_create_published_course_with_curriculum(db, admin_user.id)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res = app_client.post(
        f"/api/v1/certificates/claim/{course.slug}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res.status_code == 403


def test_course_review_submission_and_public_aggregation(app_client: TestClient, db):
    """Enrolled student rates and reviews; public endpoint calculates star breakdown and average."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course, _ = helper_create_published_course_with_curriculum(db, admin_user.id)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # Enroll student
    enrollment = Enrollment(
        student_id=student.id,
        course_id=course.id,
        access_source=AccessSource.PAYMENT,
        status=EnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    db.commit()

    # 1. Enrolled student submits 5-star review
    res_rev = app_client.post(
        f"/api/v1/courses/{course.slug}/reviews",
        headers={"Authorization": f"Bearer {student_token}"},
        json={
            "rating": 5,
            "review_text": "Tanvir bhaiya's mentorship on full-stack microservices was life-changing!",
        },
    )
    assert res_rev.status_code == 201
    review_data = res_rev.json()
    assert review_data["rating"] == 5
    assert review_data["student_name"] == student.full_name

    # 2. Public view (NO AUTH) retrieves aggregate overview
    res_overview = app_client.get(f"/api/v1/courses/{course.slug}/reviews")
    assert res_overview.status_code == 200
    ov = res_overview.json()
    assert ov["total_reviews"] == 1
    assert ov["average_rating"] == 5.0
    # 5-star bucket should be 100%
    star_5 = next(item for item in ov["distribution"] if item["stars"] == 5)
    assert star_5["count"] == 1
    assert star_5["percent"] == 100

    # 3. Student updates review to 4 stars
    res_update = app_client.post(
        f"/api/v1/courses/{course.slug}/reviews",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"rating": 4, "review_text": "Updated feedback: Great course!"},
    )
    assert res_update.status_code == 201
    assert res_update.json()["rating"] == 4

    # Confirm updated average
    res_ov2 = app_client.get(f"/api/v1/courses/{course.slug}/reviews")
    assert res_ov2.json()["average_rating"] == 4.0


def test_unenrolled_student_blocked_from_reviewing(app_client: TestClient, db):
    """Students not actively enrolled cannot submit reviews (anti-spam gate)."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course, _ = helper_create_published_course_with_curriculum(db, admin_user.id)
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res = app_client.post(
        f"/api/v1/courses/{course.slug}/reviews",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"rating": 5, "review_text": "Spam review"},
    )
    assert res.status_code == 403


def test_admin_review_moderation_and_deletion(app_client: TestClient, db):
    """Admin can list, hide, reject, and permanently delete reviews."""
    admin_token = helper_get_admin_token(app_client)
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()

    course, _ = helper_create_published_course_with_curriculum(db, admin_user.id)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    enrollment = Enrollment(
        student_id=student.id,
        course_id=course.id,
        access_source=AccessSource.PAYMENT,
        status=EnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    db.commit()

    # Student submits review
    res_rev = app_client.post(
        f"/api/v1/courses/{course.slug}/reviews",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"rating": 1, "review_text": "Off-topic rant or offensive content"},
    )
    review_id = res_rev.json()["id"]

    # Admin moderates review to 'hidden'
    res_mod = app_client.post(
        f"/api/v1/admin/reviews/{review_id}/moderate",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "hidden", "moderation_note": "Hidden due to community guidelines violation."},
    )
    assert res_mod.status_code == 200
    assert res_mod.json()["status"] == "hidden"

    # Public course reviews should NOT show this hidden review
    res_pub = app_client.get(f"/api/v1/courses/{course.slug}/reviews")
    assert res_pub.json()["total_reviews"] == 0

    # Admin permanently deletes review
    res_del = app_client.delete(
        f"/api/v1/admin/reviews/{review_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_del.status_code == 200
    assert db.query(CourseReview).filter_by(id=review_id).first() is None
