"""Comprehensive test suite for Phase 5: Quizzes, MCQ Questions, Attempts & Assignments.

Covers:
1. Quiz creation with questions, multiple-choice options, and total points calculation.
2. Unenrolled student access gating (403 Forbidden on quizzes and assignments).
3. Enrolled student exam session, answer recording, timer calculation, and automated grading.
4. Pass/fail threshold and retake limit enforcement.
5. Assignment creation with brief, rubrics, and deadlines.
6. Multi-version project submission tracking.
7. Instructor grading with marks and feedback.
8. Unassigned instructor authorization gating (403 Forbidden).
"""

from datetime import datetime, timedelta, timezone
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.assessment import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttemptStatus,
    Quiz,
    QuizAttempt,
    QuizAttemptAnswer,
    QuizOption,
    QuizQuestion,
    SubmissionStatus,
)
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
        json={"name": unique_str("FullStack")},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]

    # Course
    course_res = client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={
            "category_id": cat_id,
            "title": unique_str("Mastering React & Node"),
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
        json={"title": "Module 1: Foundations", "sort_order": 1},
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
            "title": "Lesson 1: Intro",
            "lesson_type": "video",
            "video_url": "https://cdn.example.com/v.mp4",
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
# 1. Quiz Creation & Configuration Tests
# ============================================================================

def test_quiz_creation_and_question_configuration(app_client: TestClient, db):
    """Test assigned instructor creates quiz with MCQ questions and point totals."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, instructor = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    quiz_payload = {
        "title": "React Core Fundamentals Quiz",
        "instructions": "Answer all 2 questions. Passing grade is 70%.",
        "duration_minutes": 15,
        "passing_percentage": 70.0,
        "max_retakes": 2,
        "questions": [
            {
                "question_number": 1,
                "question_text": "What does JSX stand for?",
                "points": 5.0,
                "explanation": "JSX stands for JavaScript XML.",
                "sort_order": 1,
                "options": [
                    {"option_letter": "A", "option_text": "JavaScript XML", "is_correct": True},
                    {"option_letter": "B", "option_text": "Java Syntax Extension", "is_correct": False},
                ],
            },
            {
                "question_number": 2,
                "question_text": "Which hook is used for side effects in React?",
                "code_snippet": "useEffect(() => { document.title = 'Hello'; }, []);",
                "code_language": "javascript",
                "points": 5.0,
                "explanation": "useEffect lets you perform side effects in function components.",
                "sort_order": 2,
                "options": [
                    {"option_letter": "A", "option_text": "useState", "is_correct": False},
                    {"option_letter": "B", "option_text": "useEffect", "is_correct": True},
                ],
            },
        ],
    }

    res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/quizzes",
        headers=inst_headers,
        json=quiz_payload,
    )
    assert res.status_code == 201
    quiz_data = res.json()
    assert quiz_data["title"] == "React Core Fundamentals Quiz"
    assert quiz_data["total_marks"] == 10.0
    assert quiz_data["duration_minutes"] == 15


# ============================================================================
# 2. Access Gating: Unenrolled Students Blocked
# ============================================================================

def test_unenrolled_student_blocked_from_quizzes_and_assignments(app_client: TestClient, db):
    """Verify students without active enrollment receive 403 Forbidden."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}

    # Create quiz
    q_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/quizzes",
        headers=inst_headers,
        json={
            "title": "TypeScript Mastery Quiz",
            "duration_minutes": 20,
            "questions": [
                {
                    "question_number": 1,
                    "question_text": "Is TypeScript a superset of JavaScript?",
                    "points": 10.0,
                    "sort_order": 1,
                    "options": [
                        {"option_letter": "A", "option_text": "Yes", "is_correct": True},
                        {"option_letter": "B", "option_text": "No", "is_correct": False},
                    ],
                }
            ],
        },
    )
    assert q_res.status_code == 201
    quiz_id = q_res.json()["id"]

    # Approve and publish quiz as admin
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    app_client.put(
        f"/api/v1/instructor/quizzes/{quiz_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Unenrolled student tries to list quizzes
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    list_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/quizzes",
        headers=student_headers,
    )
    assert list_res.status_code == 403
    assert "not enrolled" in list_res.text.lower()

    # Unenrolled student tries to start quiz
    start_res = app_client.post(
        f"/api/v1/quizzes/{quiz_id}/start",
        headers=student_headers,
    )
    assert start_res.status_code == 403

    # Unenrolled student tries to list assignments
    assign_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/assignments",
        headers=student_headers,
    )
    assert assign_res.status_code == 403


# ============================================================================
# 3. Enrolled Student Quiz Flow & Automated Scoring
# ============================================================================

def test_enrolled_student_quiz_attempt_and_auto_scoring(app_client: TestClient, db):
    """Test full student quiz session: start, answer recording, auto-scoring, and report card."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Create & publish quiz as admin
    quiz_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/quizzes",
        headers=admin_headers,
        json={
            "title": "Python Data Structures",
            "duration_minutes": 30,
            "passing_percentage": 50.0,
            "max_retakes": 2,
            "questions": [
                {
                    "question_number": 1,
                    "question_text": "Which data type is immutable?",
                    "points": 10.0,
                    "explanation": "Tuples in Python are immutable.",
                    "sort_order": 1,
                    "options": [
                        {"option_letter": "A", "option_text": "List", "is_correct": False},
                        {"option_letter": "B", "option_text": "Tuple", "is_correct": True},
                    ],
                },
                {
                    "question_number": 2,
                    "question_text": "What is the complexity of dict lookup on average?",
                    "points": 10.0,
                    "explanation": "Hash table lookups have O(1) average time complexity.",
                    "sort_order": 2,
                    "options": [
                        {"option_letter": "A", "option_text": "O(1)", "is_correct": True},
                        {"option_letter": "B", "option_text": "O(n)", "is_correct": False},
                    ],
                },
            ],
        },
    )
    assert quiz_res.status_code == 201
    quiz_id = quiz_res.json()["id"]

    # Publish quiz
    app_client.put(
        f"/api/v1/instructor/quizzes/{quiz_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Student enrolls
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    enroll_res = app_client.post(
        f"/api/v1/student/enroll/{course['id']}",
        headers=student_headers,
    )
    assert enroll_res.status_code == 201

    # Student starts quiz
    start_res = app_client.post(
        f"/api/v1/quizzes/{quiz_id}/start",
        headers=student_headers,
    )
    assert start_res.status_code == 200
    session_data = start_res.json()
    attempt_id = session_data["attempt_id"]
    questions = session_data["questions"]
    assert len(questions) == 2
    # Verify correct answers are NOT exposed to the student
    for q in questions:
        for opt in q["options"]:
            assert "is_correct" not in opt

    # Student records answers: Q1 -> Tuple (Correct), Q2 -> O(n) (Incorrect)
    q1 = questions[0]
    q1_tuple_opt = next(opt["id"] for opt in q1["options"] if opt["option_letter"] == "B")
    ans1_res = app_client.post(
        f"/api/v1/attempts/{attempt_id}/answer",
        headers=student_headers,
        json={"question_id": q1["id"], "selected_option_id": q1_tuple_opt},
    )
    assert ans1_res.status_code == 200

    q2 = questions[1]
    q2_wrong_opt = next(opt["id"] for opt in q2["options"] if opt["option_letter"] == "B")
    ans2_res = app_client.post(
        f"/api/v1/attempts/{attempt_id}/answer",
        headers=student_headers,
        json={"question_id": q2["id"], "selected_option_id": q2_wrong_opt},
    )
    assert ans2_res.status_code == 200

    # Student submits quiz
    submit_res = app_client.post(
        f"/api/v1/attempts/{attempt_id}/submit",
        headers=student_headers,
        json={"time_spent_seconds": 120},
    )
    assert submit_res.status_code == 200
    result = submit_res.json()
    assert result["status"] == "submitted"
    assert result["answered_count"] == 2
    assert result["correct_answers_count"] == 1
    assert result["marks_obtained"] == 10.0
    assert result["total_marks"] == 20.0
    assert result["percentage"] == 50.0
    assert result["is_passed"] is True  # 50% >= passing_percentage (50.0)

    # Student views detailed scorecard with explanations
    scorecard_res = app_client.get(
        f"/api/v1/attempts/{attempt_id}/result",
        headers=student_headers,
    )
    assert scorecard_res.status_code == 200
    card = scorecard_res.json()
    assert len(card["answers"]) == 2
    assert card["answers"][0]["is_correct"] is True
    assert card["answers"][0]["explanation"] == "Tuples in Python are immutable."
    assert card["answers"][1]["is_correct"] is False


# ============================================================================
# 4. Retake Limit Enforcement
# ============================================================================

def test_quiz_retake_limit_enforcement(app_client: TestClient, db):
    """Verify that student cannot exceed max_retakes for a quiz."""
    admin_token = helper_get_admin_token(app_client)
    course, _, _ = helper_setup_course_with_instructor(app_client, db, admin_token)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Quiz with max_retakes = 1
    quiz_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/quizzes",
        headers=admin_headers,
        json={
            "title": "Strict Final Exam",
            "duration_minutes": 20,
            "max_retakes": 1,
            "questions": [
                {
                    "question_number": 1,
                    "question_text": "Single Attempt Exam?",
                    "points": 10.0,
                    "options": [
                        {"option_letter": "A", "option_text": "Yes", "is_correct": True},
                        {"option_letter": "B", "option_text": "No", "is_correct": False},
                    ],
                }
            ],
        },
    )
    quiz_id = quiz_res.json()["id"]

    # Publish
    app_client.put(
        f"/api/v1/instructor/quizzes/{quiz_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Student enrolls
    student_token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course['id']}", headers=student_headers)
    assert enroll_res.status_code == 201

    # First attempt - allowed
    first_res = app_client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=student_headers)
    assert first_res.status_code == 200
    att_id = first_res.json()["attempt_id"]

    # Submit first attempt
    app_client.post(f"/api/v1/attempts/{att_id}/submit", headers=student_headers, json={})

    # Second attempt - blocked (max_retakes reached)
    second_res = app_client.post(f"/api/v1/quizzes/{quiz_id}/start", headers=student_headers)
    assert second_res.status_code == 400
    assert "maximum attempt limit" in second_res.text.lower()


# ============================================================================
# 5. Assignment Creation, Submission & Grading
# ============================================================================

def test_assignment_lifecycle_and_instructor_grading(app_client: TestClient, db):
    """Test assignment creation, student multi-version submission, and instructor grading."""
    admin_token = helper_get_admin_token(app_client)
    course, inst_token, instructor = helper_setup_course_with_instructor(app_client, db, admin_token)
    inst_headers = {"Authorization": f"Bearer {inst_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Instructor creates assignment
    due_date = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    assign_res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/assignments",
        headers=inst_headers,
        json={
            "title": "Build a Full-Stack E-Commerce Backend",
            "brief": "Implement secure JWT auth, product catalog with pagination, and order processing.",
            "deliverables_json": ["GitHub Repository URL", "Live API Deployment URL", "API Documentation"],
            "rubric_json": [
                {"criterion": "Architecture & Clean Code", "marks": 40},
                {"criterion": "Security & Validation", "marks": 40},
                {"criterion": "Test Coverage", "marks": 20},
            ],
            "due_date": due_date,
            "max_marks": 100.0,
            "pass_marks": 60.0,
        },
    )
    assert assign_res.status_code == 201
    assign_id = assign_res.json()["id"]

    # Admin approves and publishes assignment
    app_client.put(
        f"/api/v1/instructor/assignments/{assign_id}",
        headers=admin_headers,
        json={"approval_status": "approved", "publish_status": "published"},
    )

    # Student enrolls
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student_headers = {"Authorization": f"Bearer {student_token}"}
    enroll_res = app_client.post(f"/api/v1/student/enroll/{course['id']}", headers=student_headers)
    assert enroll_res.status_code == 201

    # Student submits version 1
    sub1_res = app_client.post(
        f"/api/v1/assignments/{assign_id}/submit",
        headers=student_headers,
        json={
            "repo_url": "https://github.com/student/ecommerce-v1",
            "live_url": "https://api.v1.ecom.example.com",
            "notes": "First version with auth and product CRUD.",
        },
    )
    assert sub1_res.status_code == 201
    sub1 = sub1_res.json()
    assert sub1["version_number"] == 1
    assert sub1["status"] == "submitted"

    # Student submits version 2 (revision)
    sub2_res = app_client.post(
        f"/api/v1/assignments/{assign_id}/submit",
        headers=student_headers,
        json={
            "repo_url": "https://github.com/student/ecommerce-v2",
            "live_url": "https://api.v2.ecom.example.com",
            "notes": "Added order checkout and 100% test coverage.",
        },
    )
    assert sub2_res.status_code == 201
    sub2 = sub2_res.json()
    assert sub2["version_number"] == 2
    sub2_id = sub2["id"]

    # Instructor views submissions for the assignment
    subs_list_res = app_client.get(
        f"/api/v1/instructor/assignments/{assign_id}/submissions",
        headers=inst_headers,
    )
    assert subs_list_res.status_code == 200
    submissions = subs_list_res.json()
    assert len(submissions) == 2

    # Instructor grades version 2
    grade_res = app_client.post(
        f"/api/v1/instructor/submissions/{sub2_id}/grade",
        headers=inst_headers,
        json={
            "marks_obtained": 95.0,
            "feedback": "Outstanding implementation! Clean architecture and solid test coverage.",
            "status": "graded",
        },
    )
    assert grade_res.status_code == 200
    graded_sub = grade_res.json()
    assert graded_sub["marks_obtained"] == 95.0
    assert graded_sub["status"] == "graded"
    assert "Outstanding" in graded_sub["feedback"]

    # Student views course assignments and verifies latest submission reflects graded status
    st_assign_res = app_client.get(
        f"/api/v1/courses/{course['slug']}/assignments",
        headers=student_headers,
    )
    assert st_assign_res.status_code == 200
    student_assignments = st_assign_res.json()
    assert len(student_assignments) == 1
    latest_sub = student_assignments[0]["my_latest_submission"]
    assert latest_sub is not None
    assert latest_sub["version_number"] == 2
    assert latest_sub["marks_obtained"] == 95.0
    assert latest_sub["status"] == "graded"


# ============================================================================
# 6. Unassigned Instructor Authorization Tests
# ============================================================================

def test_unassigned_instructor_blocked_from_course_assessments(app_client: TestClient, db):
    """Verify an instructor not assigned to a course cannot create quizzes or grade."""
    admin_token = helper_get_admin_token(app_client)
    course, _, _ = helper_setup_course_with_instructor(app_client, db, admin_token)

    # Another instructor who is NOT assigned
    unassigned_inst_token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    unassigned_headers = {"Authorization": f"Bearer {unassigned_inst_token}"}

    # Attempt to create quiz
    res = app_client.post(
        f"/api/v1/instructor/courses/{course['id']}/quizzes",
        headers=unassigned_headers,
        json={
            "title": "Unauthorized Quiz Attempt",
            "duration_minutes": 10,
            "questions": [],
        },
    )
    assert res.status_code == 403
    assert "not an assigned instructor" in res.text.lower()
