"""Domain service for Quizzes, MCQ Questions, Student Attempts, Assignments & Submissions (Phase 5).

Enforces:
- Access Control: Only enrolled students can start quizzes and submit assignments (403 Forbidden).
- Admin & Instructor Course Access: Instructors must be actively assigned to the course.
- Quizzes: Duration enforcement, retake limits, automated scoring, pass/fail threshold calculation.
- Questions: Single choice MCQs, points allocation, answer explanations.
- Assignments: Briefs, deliverables, rubrics, due dates, multi-version submissions.
- Grading: Instructor feedback, marks recording, and status updates.
"""

from datetime import datetime, timedelta, timezone
import re
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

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
from app.models.course import ApprovalStatus, Course, CourseInstructor, CourseSection, PublishStatus
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.user import User, UserProfile, UserRole
from app.schemas.assessment import (
    AssignmentCreate,
    AssignmentGradeRequest,
    AssignmentResponse,
    AssignmentSubmissionCreate,
    AssignmentSubmissionResponse,
    AssignmentUpdate,
    QuizAnswerSubmitRequest,
    QuizAttemptAnswerResponse,
    QuizCreate,
    QuizDetailResponse,
    QuizOptionAdminResponse,
    QuizOptionResponse,
    QuizQuestionAdminResponse,
    QuizQuestionCreate,
    QuizQuestionResponse,
    QuizQuestionUpdate,
    QuizResultResponse,
    QuizStartResponse,
    QuizSubmitRequest,
    QuizSummaryResponse,
    QuizUpdate,
)
from app.services.audit import log_security_event
from app.services.course import verify_instructor_course_access
from app.services.enrollment import verify_student_course_access


def get_utc_now() -> datetime:
    """Return naive UTC timestamp matching MySQL DateTime column format."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def slugify(text: str) -> str:
    """Convert string to clean SEO-friendly lowercase slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def generate_unique_assessment_slug(
    db: Session,
    model: type[Quiz | Assignment],
    title: str,
    course_id: int,
    current_id: int | None = None,
) -> str:
    """Generate collision-free slug within a specific course."""
    base_slug = slugify(title)
    if not base_slug:
        base_slug = "assessment"

    slug = base_slug
    counter = 1
    while True:
        query = db.query(model.id).filter(
            model.course_id == course_id,
            model.slug == slug,
        )
        if current_id is not None:
            query = query.filter(model.id != current_id)
        exists = query.first()
        if not exists:
            return slug
        counter += 1
        slug = f"{base_slug}-{counter}"


# ============================================================================
# 1. Instructor & Admin Quiz Management
# ============================================================================

def create_quiz(
    db: Session,
    course_id: int,
    data: QuizCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Quiz:
    """Create a new quiz assessment inside a course."""
    verify_instructor_course_access(db, course_id, user)

    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    if data.section_id:
        sec = db.query(CourseSection).filter(
            CourseSection.id == data.section_id,
            CourseSection.course_id == course_id,
            CourseSection.deleted_at.is_(None),
        ).first()
        if not sec:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid section ID for this course.")

    slug = generate_unique_assessment_slug(db, Quiz, data.slug or data.title, course_id)

    # Determine approval status based on role
    approval_status = ApprovalStatus.APPROVED if user.role == UserRole.ADMIN else ApprovalStatus.DRAFT
    publish_status = PublishStatus.UNPUBLISHED

    quiz = Quiz(
        course_id=course_id,
        section_id=data.section_id,
        title=data.title.strip(),
        slug=slug,
        description=data.description,
        instructions=data.instructions,
        duration_minutes=data.duration_minutes,
        total_marks=data.total_marks,
        passing_percentage=data.passing_percentage,
        max_retakes=data.max_retakes,
        approval_status=approval_status,
        publish_status=publish_status,
        created_by=user.id,
    )
    db.add(quiz)
    db.flush()

    # Add questions if provided
    total_q_points = 0.0
    for q_data in data.questions:
        q = QuizQuestion(
            quiz_id=quiz.id,
            question_number=q_data.question_number,
            question_text=q_data.question_text.strip(),
            code_snippet=q_data.code_snippet,
            code_language=q_data.code_language,
            question_type=q_data.question_type,
            points=q_data.points,
            explanation=q_data.explanation,
            sort_order=q_data.sort_order,
        )
        db.add(q)
        db.flush()
        total_q_points += float(q_data.points)

        for opt in q_data.options:
            db.add(
                QuizOption(
                    question_id=q.id,
                    option_letter=opt.option_letter.strip().upper(),
                    option_text=opt.option_text.strip(),
                    is_correct=opt.is_correct,
                )
            )

    if total_q_points > 0 and len(data.questions) > 0:
        quiz.total_marks = total_q_points

    log_security_event(
        db,
        action="quiz_created",
        entity_type="quiz",
        entity_id=quiz.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": quiz.title, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(quiz)
    return quiz


def update_quiz(
    db: Session,
    quiz_id: int,
    data: QuizUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Quiz:
    """Update quiz parameters or publish status."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.deleted_at.is_(None)).first()
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    verify_instructor_course_access(db, quiz.course_id, user)

    if data.title is not None:
        quiz.title = data.title.strip()
    if data.slug is not None:
        quiz.slug = generate_unique_assessment_slug(db, Quiz, data.slug, quiz.course_id, current_id=quiz.id)
    if data.description is not None:
        quiz.description = data.description
    if data.instructions is not None:
        quiz.instructions = data.instructions
    if data.duration_minutes is not None:
        quiz.duration_minutes = data.duration_minutes
    if data.total_marks is not None:
        quiz.total_marks = data.total_marks
    if data.passing_percentage is not None:
        quiz.passing_percentage = data.passing_percentage
    if data.max_retakes is not None:
        quiz.max_retakes = data.max_retakes
    if data.section_id is not None:
        quiz.section_id = data.section_id

    # Admin can change approval & publish directly
    if user.role == UserRole.ADMIN:
        if data.approval_status is not None:
            quiz.approval_status = data.approval_status
        if data.publish_status is not None:
            quiz.publish_status = data.publish_status
    elif data.publish_status is not None:
        # Instructors can toggle publish only if already approved
        if quiz.approval_status != ApprovalStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quiz must be approved by administration before publishing.",
            )
        quiz.publish_status = data.publish_status

    log_security_event(
        db,
        action="quiz_updated",
        entity_type="quiz",
        entity_id=quiz.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(quiz)
    return quiz


def delete_quiz(
    db: Session,
    quiz_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft delete a quiz assessment."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.deleted_at.is_(None)).first()
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    verify_instructor_course_access(db, quiz.course_id, user)

    quiz.deleted_at = get_utc_now()
    quiz.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="quiz_deleted",
        entity_type="quiz",
        entity_id=quiz.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def add_quiz_question(
    db: Session,
    quiz_id: int,
    data: QuizQuestionCreate,
    user: User,
) -> QuizQuestion:
    """Add a question with multiple-choice options to a quiz."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.deleted_at.is_(None)).first()
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    verify_instructor_course_access(db, quiz.course_id, user)

    q = QuizQuestion(
        quiz_id=quiz.id,
        question_number=data.question_number,
        question_text=data.question_text.strip(),
        code_snippet=data.code_snippet,
        code_language=data.code_language,
        question_type=data.question_type,
        points=data.points,
        explanation=data.explanation,
        sort_order=data.sort_order,
    )
    db.add(q)
    db.flush()

    has_correct = False
    for opt in data.options:
        if opt.is_correct:
            has_correct = True
        db.add(
            QuizOption(
                question_id=q.id,
                option_letter=opt.option_letter.strip().upper(),
                option_text=opt.option_text.strip(),
                is_correct=opt.is_correct,
            )
        )

    if not has_correct:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one option must be marked as correct.",
        )

    # Recalculate total quiz marks
    total = (
        db.query(func.coalesce(func.sum(QuizQuestion.points), 0.0))
        .filter(QuizQuestion.quiz_id == quiz.id)
        .scalar()
    )
    quiz.total_marks = total

    db.commit()
    db.refresh(q)
    return q


def update_quiz_question(
    db: Session,
    question_id: int,
    data: QuizQuestionUpdate,
    user: User,
) -> QuizQuestion:
    """Update question content, points, explanation, and options."""
    q = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    verify_instructor_course_access(db, q.quiz.course_id, user)

    if data.question_number is not None:
        q.question_number = data.question_number
    if data.question_text is not None:
        q.question_text = data.question_text.strip()
    if data.code_snippet is not None:
        q.code_snippet = data.code_snippet
    if data.code_language is not None:
        q.code_language = data.code_language
    if data.question_type is not None:
        q.question_type = data.question_type
    if data.points is not None:
        q.points = data.points
    if data.explanation is not None:
        q.explanation = data.explanation
    if data.sort_order is not None:
        q.sort_order = data.sort_order

    if data.options is not None:
        # Replace options
        db.query(QuizOption).filter(QuizOption.question_id == q.id).delete()
        has_correct = False
        for opt in data.options:
            if opt.is_correct:
                has_correct = True
            db.add(
                QuizOption(
                    question_id=q.id,
                    option_letter=opt.option_letter.strip().upper(),
                    option_text=opt.option_text.strip(),
                    is_correct=opt.is_correct,
                )
            )
        if not has_correct:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one option must be marked as correct.",
            )

    # Recalculate total marks
    db.flush()
    total = (
        db.query(func.coalesce(func.sum(QuizQuestion.points), 0.0))
        .filter(QuizQuestion.quiz_id == q.quiz_id)
        .scalar()
    )
    q.quiz.total_marks = total

    db.commit()
    db.refresh(q)
    return q


def delete_quiz_question(db: Session, question_id: int, user: User) -> None:
    """Delete a question from a quiz."""
    q = db.query(QuizQuestion).filter(QuizQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    verify_instructor_course_access(db, q.quiz.course_id, user)
    quiz_id = q.quiz_id

    db.delete(q)
    db.flush()

    # Recalculate total marks
    total = (
        db.query(func.coalesce(func.sum(QuizQuestion.points), 0.0))
        .filter(QuizQuestion.quiz_id == quiz_id)
        .scalar()
    )
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if quiz:
        quiz.total_marks = total

    db.commit()


def list_course_quizzes_instructor(db: Session, course_id: int, user: User) -> list[dict[str, Any]]:
    """List all quizzes in course workspace (including draft & unpublished) for instructors/admin."""
    verify_instructor_course_access(db, course_id, user)

    quizzes = (
        db.query(Quiz)
        .options(joinedload(Quiz.section))
        .filter(Quiz.course_id == course_id, Quiz.deleted_at.is_(None))
        .order_by(Quiz.id.desc())
        .all()
    )

    results = []
    for q in quizzes:
        q_count = db.query(func.count(QuizQuestion.id)).filter(QuizQuestion.quiz_id == q.id).scalar() or 0
        att_count = db.query(func.count(QuizAttempt.id)).filter(QuizAttempt.quiz_id == q.id).scalar() or 0
        results.append({
            "id": q.id,
            "course_id": q.course_id,
            "section_id": q.section_id,
            "section_title": q.section.title if q.section else None,
            "title": q.title,
            "slug": q.slug,
            "description": q.description,
            "instructions": q.instructions,
            "duration_minutes": q.duration_minutes,
            "total_marks": float(q.total_marks),
            "passing_percentage": float(q.passing_percentage),
            "max_retakes": q.max_retakes,
            "questions_count": q_count,
            "attempts_count": att_count,
            "best_percentage": None,
            "is_passed": False,
            "approval_status": q.approval_status,
            "publish_status": q.publish_status,
            "created_at": q.created_at,
        })
    return results


def get_quiz_admin_detail(db: Session, quiz_id: int, user: User) -> QuizDetailResponse:
    """Full quiz details including questions and answer options with keys."""
    quiz = (
        db.query(Quiz)
        .options(
            joinedload(Quiz.section),
            joinedload(Quiz.questions).joinedload(QuizQuestion.options),
        )
        .filter(Quiz.id == quiz_id, Quiz.deleted_at.is_(None))
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    verify_instructor_course_access(db, quiz.course_id, user)

    q_responses = []
    for q in sorted(quiz.questions, key=lambda x: x.sort_order):
        opt_responses = [
            QuizOptionResponse(
                id=opt.id,
                option_letter=opt.option_letter,
                option_text=opt.option_text,
            )
            for opt in sorted(q.options, key=lambda x: x.option_letter)
        ]
        q_responses.append(
            QuizQuestionResponse(
                id=q.id,
                question_number=q.question_number,
                question_text=q.question_text,
                code_snippet=q.code_snippet,
                code_language=q.code_language,
                question_type=q.question_type,
                points=float(q.points),
                sort_order=q.sort_order,
                options=opt_responses,
            )
        )

    return QuizDetailResponse(
        id=quiz.id,
        course_id=quiz.course_id,
        section_id=quiz.section_id,
        section_title=quiz.section.title if quiz.section else None,
        title=quiz.title,
        slug=quiz.slug,
        description=quiz.description,
        instructions=quiz.instructions,
        duration_minutes=quiz.duration_minutes,
        total_marks=float(quiz.total_marks),
        passing_percentage=float(quiz.passing_percentage),
        max_retakes=quiz.max_retakes,
        questions_count=len(quiz.questions),
        attempts_count=len(quiz.attempts),
        best_percentage=None,
        is_passed=False,
        approval_status=quiz.approval_status,
        publish_status=quiz.publish_status,
        created_at=quiz.created_at,
        questions=q_responses,
    )


# ============================================================================
# 2. Student Quiz Lifecycle (Gated, Timed, Auto-Scored)
# ============================================================================

def list_student_quizzes(db: Session, course_slug: str, user: User) -> list[QuizSummaryResponse]:
    """Retrieve quizzes visible to enrolled students with personal progress summary."""
    course = db.query(Course).filter(Course.slug == course_slug, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    # Access gating: Unenrolled students are rejected with 403 Forbidden
    verify_student_course_access(db, user, course.id)

    quizzes = (
        db.query(Quiz)
        .options(joinedload(Quiz.section))
        .filter(
            Quiz.course_id == course.id,
            Quiz.approval_status == ApprovalStatus.APPROVED,
            Quiz.publish_status == PublishStatus.PUBLISHED,
            Quiz.deleted_at.is_(None),
        )
        .order_by(Quiz.id.asc())
        .all()
    )

    summaries = []
    for q in quizzes:
        q_count = db.query(func.count(QuizQuestion.id)).filter(QuizQuestion.quiz_id == q.id).scalar() or 0

        # Student's attempts
        attempts = (
            db.query(QuizAttempt)
            .filter(QuizAttempt.quiz_id == q.id, QuizAttempt.student_id == user.id)
            .all()
        )
        attempts_count = len(attempts)
        best_pct = max([float(a.percentage) for a in attempts if a.status == AttemptStatus.SUBMITTED], default=None)
        is_passed = any([a.is_passed for a in attempts])

        summaries.append(
            QuizSummaryResponse(
                id=q.id,
                course_id=q.course_id,
                section_id=q.section_id,
                section_title=q.section.title if q.section else None,
                title=q.title,
                slug=q.slug,
                description=q.description,
                instructions=q.instructions,
                duration_minutes=q.duration_minutes,
                total_marks=float(q.total_marks),
                passing_percentage=float(q.passing_percentage),
                max_retakes=q.max_retakes,
                questions_count=q_count,
                attempts_count=attempts_count,
                best_percentage=best_pct,
                is_passed=is_passed,
                approval_status=q.approval_status,
                publish_status=q.publish_status,
                created_at=q.created_at,
            )
        )

    return summaries


def start_quiz_attempt(db: Session, quiz_id: int, user: User) -> QuizStartResponse:
    """Initialize a timed quiz session for an enrolled student."""
    quiz = (
        db.query(Quiz)
        .options(
            joinedload(Quiz.questions).joinedload(QuizQuestion.options)
        )
        .filter(Quiz.id == quiz_id, Quiz.deleted_at.is_(None))
        .first()
    )
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")

    if not quiz.is_visible_to_students() and user.role not in [UserRole.ADMIN, UserRole.INSTRUCTOR]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This quiz is not currently available.")

    # Enrollment verification: MUST be actively enrolled
    enrollment = verify_student_course_access(db, user, quiz.course_id)
    if not enrollment and user.role != UserRole.ADMIN:
        # Fallback query if instructor accessing
        enrollment = db.query(Enrollment).filter(
            Enrollment.student_id == user.id, Enrollment.course_id == quiz.course_id
        ).first()

    now = get_utc_now()

    # Check for active existing attempt
    active_attempt = (
        db.query(QuizAttempt)
        .filter(
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.student_id == user.id,
            QuizAttempt.status == AttemptStatus.IN_PROGRESS,
        )
        .order_by(QuizAttempt.id.desc())
        .first()
    )

    if active_attempt:
        # Check if expired
        expires_at = active_attempt.started_at + timedelta(minutes=quiz.duration_minutes)
        if now > (expires_at + timedelta(minutes=2)):
            # Mark timed out
            active_attempt.status = AttemptStatus.TIMED_OUT
            active_attempt.submitted_at = expires_at
            db.commit()
        else:
            # Return currently active attempt
            return _build_quiz_start_response(active_attempt, quiz, expires_at)

    # Check retake limit
    completed_attempts = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.quiz_id == quiz.id, QuizAttempt.student_id == user.id)
        .scalar()
        or 0
    )
    if completed_attempts >= quiz.max_retakes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum attempt limit ({quiz.max_retakes}) reached for this quiz.",
        )

    enrollment_id = enrollment.id if enrollment else 1  # For admin testing
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        student_id=user.id,
        enrollment_id=enrollment_id,
        attempt_number=completed_attempts + 1,
        status=AttemptStatus.IN_PROGRESS,
        total_questions=len(quiz.questions),
        total_marks=quiz.total_marks,
        started_at=now,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    expires_at = now + timedelta(minutes=quiz.duration_minutes)
    return _build_quiz_start_response(attempt, quiz, expires_at)


def _build_quiz_start_response(attempt: QuizAttempt, quiz: Quiz, expires_at: datetime) -> QuizStartResponse:
    """Build sanitized question list where correct answers are strictly excluded."""
    question_payloads = []
    for q in sorted(quiz.questions, key=lambda x: x.sort_order):
        opt_payloads = [
            QuizOptionResponse(
                id=opt.id,
                option_letter=opt.option_letter,
                option_text=opt.option_text,
            )
            for opt in sorted(q.options, key=lambda x: x.option_letter)
        ]
        question_payloads.append(
            QuizQuestionResponse(
                id=q.id,
                question_number=q.question_number,
                question_text=q.question_text,
                code_snippet=q.code_snippet,
                code_language=q.code_language,
                question_type=q.question_type,
                points=float(q.points),
                sort_order=q.sort_order,
                options=opt_payloads,
            )
        )

    return QuizStartResponse(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        duration_minutes=quiz.duration_minutes,
        total_marks=float(quiz.total_marks),
        total_questions=len(question_payloads),
        attempt_number=attempt.attempt_number,
        max_retakes=quiz.max_retakes,
        started_at=attempt.started_at,
        expires_at=expires_at,
        questions=question_payloads,
    )


def record_quiz_answer(
    db: Session,
    attempt_id: int,
    data: QuizAnswerSubmitRequest,
    user: User,
) -> None:
    """Record student's selected option or flag status during an in-progress attempt."""
    attempt = db.query(QuizAttempt).filter(QuizAttempt.id == attempt_id).first()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment session not found.")

    if attempt.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to edit this session.")

    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz attempt is already closed.")

    # Check timeout (with 2-minute latency buffer)
    now = get_utc_now()
    quiz = attempt.quiz
    max_duration = timedelta(minutes=quiz.duration_minutes, seconds=120)
    if (now - attempt.started_at) > max_duration:
        attempt.status = AttemptStatus.TIMED_OUT
        attempt.submitted_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session has timed out. Please submit your quiz.",
        )

    # Verify question belongs to this quiz
    question = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.id == data.question_id, QuizQuestion.quiz_id == quiz.id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question not part of this quiz.")

    # Verify option belongs to this question if provided
    if data.selected_option_id is not None:
        opt = db.query(QuizOption).filter(
            QuizOption.id == data.selected_option_id,
            QuizOption.question_id == question.id,
        ).first()
        if not opt:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid option selection.")

    # Record or update answer
    answer = (
        db.query(QuizAttemptAnswer)
        .filter(
            QuizAttemptAnswer.attempt_id == attempt.id,
            QuizAttemptAnswer.question_id == data.question_id,
        )
        .first()
    )

    if answer:
        answer.selected_option_id = data.selected_option_id
        answer.is_flagged = data.is_flagged
    else:
        answer = QuizAttemptAnswer(
            attempt_id=attempt.id,
            question_id=data.question_id,
            selected_option_id=data.selected_option_id,
            is_flagged=data.is_flagged,
            is_correct=False,
            points_awarded=0.00,
        )
        db.add(answer)

    db.commit()


def submit_quiz_attempt(
    db: Session,
    attempt_id: int,
    data: QuizSubmitRequest,
    user: User,
) -> QuizResultResponse:
    """Finalize quiz attempt, evaluate answers against answer keys, calculate score and percentage."""
    attempt = (
        db.query(QuizAttempt)
        .options(
            joinedload(QuizAttempt.quiz).joinedload(Quiz.questions).joinedload(QuizQuestion.options),
            joinedload(QuizAttempt.answers),
        )
        .filter(QuizAttempt.id == attempt_id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment session not found.")

    if attempt.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to submit this session.")

    if attempt.status == AttemptStatus.SUBMITTED:
        return get_quiz_result(db, attempt.id, user)

    quiz = attempt.quiz
    now = get_utc_now()

    # Build answer mapping
    existing_answers = {ans.question_id: ans for ans in attempt.answers}

    # Ingest answers passed directly in the submission payload, if any
    if data.answers:
        for submitted_ans in data.answers:
            target_ans = existing_answers.get(submitted_ans.question_id)
            if not target_ans:
                target_ans = QuizAttemptAnswer(
                    attempt_id=attempt.id,
                    question_id=submitted_ans.question_id,
                    selected_option_id=submitted_ans.selected_option_id,
                    is_flagged=submitted_ans.is_flagged or False,
                    is_correct=False,
                    points_awarded=0.00,
                )
                db.add(target_ans)
                existing_answers[submitted_ans.question_id] = target_ans
            else:
                target_ans.selected_option_id = submitted_ans.selected_option_id
                if submitted_ans.is_flagged is not None:
                    target_ans.is_flagged = submitted_ans.is_flagged
        db.flush()

    marks_obtained = 0.00
    correct_count = 0
    answered_count = 0

    for question in quiz.questions:
        ans = existing_answers.get(question.id)
        correct_option = next((opt for opt in question.options if opt.is_correct), None)

        if ans and ans.selected_option_id:
            answered_count += 1
            if correct_option and ans.selected_option_id == correct_option.id:
                correct_count += 1
                ans.is_correct = True
                ans.points_awarded = question.points
                marks_obtained += float(question.points)
            else:
                ans.is_correct = False
                ans.points_awarded = 0.00
        else:
            if not ans:
                # Add unattempted answer record
                ans = QuizAttemptAnswer(
                    attempt_id=attempt.id,
                    question_id=question.id,
                    selected_option_id=None,
                    is_flagged=False,
                    is_correct=False,
                    points_awarded=0.00,
                )
                db.add(ans)
            else:
                ans.is_correct = False
                ans.points_awarded = 0.00

    total_possible = float(quiz.total_marks) if quiz.total_marks > 0 else (
        sum([float(q.points) for q in quiz.questions]) or 1.00
    )
    percentage = round((marks_obtained / total_possible) * 100, 2)
    is_passed = percentage >= float(quiz.passing_percentage)

    time_spent = data.time_spent_seconds
    if time_spent <= 0:
        time_spent = int((now - attempt.started_at).total_seconds())

    attempt.status = AttemptStatus.SUBMITTED
    attempt.submitted_at = now
    attempt.answered_count = answered_count
    attempt.correct_answers_count = correct_count
    attempt.marks_obtained = marks_obtained
    attempt.total_marks = total_possible
    attempt.percentage = percentage
    attempt.is_passed = is_passed
    attempt.time_spent_seconds = max(0, time_spent)

    log_security_event(
        db,
        action="quiz_attempt_submitted",
        entity_type="quiz_attempt",
        entity_id=attempt.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={
            "marks_obtained": marks_obtained,
            "percentage": percentage,
            "is_passed": is_passed,
        },
    )
    db.commit()

    return get_quiz_result(db, attempt.id, user)


def get_quiz_result(db: Session, attempt_id: int, user: User) -> QuizResultResponse:
    """Retrieve complete examination scorecard with question breakdown, explanations, and answer keys."""
    attempt = (
        db.query(QuizAttempt)
        .options(
            joinedload(QuizAttempt.quiz).joinedload(Quiz.questions).joinedload(QuizQuestion.options),
            joinedload(QuizAttempt.answers),
        )
        .filter(QuizAttempt.id == attempt_id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment session not found.")

    if attempt.student_id != user.id and user.role not in [UserRole.ADMIN, UserRole.INSTRUCTOR]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this score report.")

    quiz = attempt.quiz
    answers_map = {ans.question_id: ans for ans in attempt.answers}

    breakdown = []
    for question in sorted(quiz.questions, key=lambda x: x.sort_order):
        ans = answers_map.get(question.id)
        correct_opt = next((opt for opt in question.options if opt.is_correct), None)
        selected_opt = None
        if ans and ans.selected_option_id:
            selected_opt = next((opt for opt in question.options if opt.id == ans.selected_option_id), None)

        breakdown.append(
            QuizAttemptAnswerResponse(
                question_id=question.id,
                question_number=question.question_number,
                question_text=question.question_text,
                code_snippet=question.code_snippet,
                selected_option_id=ans.selected_option_id if ans else None,
                selected_option_letter=selected_opt.option_letter if selected_opt else None,
                correct_option_id=correct_opt.id if correct_opt else None,
                correct_option_letter=correct_opt.option_letter if correct_opt else None,
                is_correct=ans.is_correct if ans else False,
                points_awarded=float(ans.points_awarded) if ans else 0.00,
                explanation=question.explanation,
            )
        )

    # Calculate retakes remaining
    student_total_attempts = (
        db.query(func.count(QuizAttempt.id))
        .filter(QuizAttempt.quiz_id == quiz.id, QuizAttempt.student_id == attempt.student_id)
        .scalar()
        or 0
    )
    retakes_remaining = max(0, quiz.max_retakes - student_total_attempts)

    return QuizResultResponse(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        student_id=attempt.student_id,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        total_questions=len(quiz.questions),
        answered_count=attempt.answered_count,
        correct_answers_count=attempt.correct_answers_count,
        marks_obtained=float(attempt.marks_obtained),
        total_marks=float(attempt.total_marks),
        percentage=float(attempt.percentage),
        passing_percentage=float(quiz.passing_percentage),
        is_passed=attempt.is_passed,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        time_spent_seconds=attempt.time_spent_seconds,
        retakes_remaining=retakes_remaining,
        answers=breakdown,
    )


# ============================================================================
# 3. Instructor & Admin Assignment Management
# ============================================================================

def create_assignment(
    db: Session,
    course_id: int,
    data: AssignmentCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Assignment:
    """Create a practical graded assignment inside a course."""
    verify_instructor_course_access(db, course_id, user)

    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    if data.section_id:
        sec = db.query(CourseSection).filter(
            CourseSection.id == data.section_id,
            CourseSection.course_id == course_id,
            CourseSection.deleted_at.is_(None),
        ).first()
        if not sec:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid section ID for this course.")

    slug = generate_unique_assessment_slug(db, Assignment, data.slug or data.title, course_id)

    approval_status = ApprovalStatus.APPROVED if user.role == UserRole.ADMIN else ApprovalStatus.DRAFT
    publish_status = PublishStatus.UNPUBLISHED

    assignment = Assignment(
        course_id=course_id,
        section_id=data.section_id,
        title=data.title.strip(),
        slug=slug,
        brief=data.brief.strip(),
        deliverables_json=data.deliverables_json,
        rubric_json=data.rubric_json,
        due_date=data.due_date,
        max_marks=data.max_marks,
        pass_marks=data.pass_marks,
        approval_status=approval_status,
        publish_status=publish_status,
        created_by=user.id,
    )
    db.add(assignment)
    db.flush()

    log_security_event(
        db,
        action="assignment_created",
        entity_type="assignment",
        entity_id=assignment.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": assignment.title, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def update_assignment(
    db: Session,
    assignment_id: int,
    data: AssignmentUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Assignment:
    """Update assignment details, rubrics, or publishing status."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id, Assignment.deleted_at.is_(None)).first()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    verify_instructor_course_access(db, assignment.course_id, user)

    if data.title is not None:
        assignment.title = data.title.strip()
    if data.slug is not None:
        assignment.slug = generate_unique_assessment_slug(db, Assignment, data.slug, assignment.course_id, current_id=assignment.id)
    if data.brief is not None:
        assignment.brief = data.brief.strip()
    if data.deliverables_json is not None:
        assignment.deliverables_json = data.deliverables_json
    if data.rubric_json is not None:
        assignment.rubric_json = data.rubric_json
    if data.due_date is not None:
        assignment.due_date = data.due_date
    if data.max_marks is not None:
        assignment.max_marks = data.max_marks
    if data.pass_marks is not None:
        assignment.pass_marks = data.pass_marks
    if data.section_id is not None:
        assignment.section_id = data.section_id

    if user.role == UserRole.ADMIN:
        if data.approval_status is not None:
            assignment.approval_status = data.approval_status
        if data.publish_status is not None:
            assignment.publish_status = data.publish_status
    elif data.publish_status is not None:
        if assignment.approval_status != ApprovalStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignment must be approved by administration before publishing.",
            )
        assignment.publish_status = data.publish_status

    log_security_event(
        db,
        action="assignment_updated",
        entity_type="assignment",
        entity_id=assignment.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def delete_assignment(
    db: Session,
    assignment_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft delete an assignment."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id, Assignment.deleted_at.is_(None)).first()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    verify_instructor_course_access(db, assignment.course_id, user)

    assignment.deleted_at = get_utc_now()
    assignment.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="assignment_deleted",
        entity_type="assignment",
        entity_id=assignment.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def list_course_assignments_instructor(db: Session, course_id: int, user: User) -> list[dict[str, Any]]:
    """List all assignments in course workspace for instructors/admins."""
    verify_instructor_course_access(db, course_id, user)

    assignments = (
        db.query(Assignment)
        .options(joinedload(Assignment.section))
        .filter(Assignment.course_id == course_id, Assignment.deleted_at.is_(None))
        .order_by(Assignment.id.desc())
        .all()
    )

    results = []
    for a in assignments:
        sub_count = db.query(func.count(AssignmentSubmission.id)).filter(
            AssignmentSubmission.assignment_id == a.id
        ).scalar() or 0
        results.append({
            "id": a.id,
            "course_id": a.course_id,
            "section_id": a.section_id,
            "section_title": a.section.title if a.section else None,
            "title": a.title,
            "slug": a.slug,
            "brief": a.brief,
            "deliverables_json": a.deliverables_json,
            "rubric_json": a.rubric_json,
            "due_date": a.due_date,
            "max_marks": float(a.max_marks),
            "pass_marks": float(a.pass_marks),
            "approval_status": a.approval_status,
            "publish_status": a.publish_status,
            "created_at": a.created_at,
            "submissions_count": sub_count,
        })
    return results


def list_assignment_submissions_instructor(
    db: Session,
    assignment_id: int,
    user: User,
) -> list[AssignmentSubmissionResponse]:
    """Retrieve all student submissions for an assignment for instructor evaluation."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    verify_instructor_course_access(db, assignment.course_id, user)

    submissions = (
        db.query(AssignmentSubmission)
        .options(
            joinedload(AssignmentSubmission.student).joinedload(User.profile),
            joinedload(AssignmentSubmission.grader).joinedload(User.profile),
        )
        .filter(AssignmentSubmission.assignment_id == assignment_id)
        .order_by(AssignmentSubmission.submitted_at.desc())
        .all()
    )

    responses = []
    for s in submissions:
        student_name = s.student.profile.full_name if s.student and s.student.profile else (
            s.student.email if s.student else "Student"
        )
        grader_name = s.grader.profile.full_name if s.grader and s.grader.profile else (
            s.grader.email if s.grader else None
        )
        responses.append(
            AssignmentSubmissionResponse(
                id=s.id,
                assignment_id=s.assignment_id,
                assignment_title=assignment.title,
                student_id=s.student_id,
                student_name=student_name,
                student_email=s.student.email if s.student else None,
                version_number=s.version_number,
                repo_url=s.repo_url,
                live_url=s.live_url,
                notes=s.notes,
                attachment_path=s.attachment_path,
                status=s.status,
                marks_obtained=float(s.marks_obtained) if s.marks_obtained is not None else None,
                max_marks=float(assignment.max_marks),
                feedback=s.feedback,
                graded_by=s.graded_by,
                grader_name=grader_name,
                graded_at=s.graded_at,
                submitted_at=s.submitted_at,
            )
        )
    return responses


def grade_assignment_submission(
    db: Session,
    submission_id: int,
    data: AssignmentGradeRequest,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AssignmentSubmissionResponse:
    """Grade a student submission with marks, qualitative feedback, and status."""
    sub = (
        db.query(AssignmentSubmission)
        .options(
            joinedload(AssignmentSubmission.assignment),
            joinedload(AssignmentSubmission.student).joinedload(User.profile),
        )
        .filter(AssignmentSubmission.id == submission_id)
        .first()
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")

    verify_instructor_course_access(db, sub.assignment.course_id, user)

    if data.marks_obtained > float(sub.assignment.max_marks):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Marks obtained cannot exceed maximum marks ({sub.assignment.max_marks}).",
        )

    now = get_utc_now()
    sub.marks_obtained = data.marks_obtained
    sub.feedback = data.feedback
    sub.status = data.status
    sub.graded_by = user.id
    sub.graded_at = now

    log_security_event(
        db,
        action="assignment_graded",
        entity_type="assignment_submission",
        entity_id=sub.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={
            "marks_obtained": data.marks_obtained,
            "status": data.status.value,
            "graded_by": user.id,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(sub)

    student_name = sub.student.profile.full_name if sub.student and sub.student.profile else (
        sub.student.email if sub.student else "Student"
    )
    grader_name = user.profile.full_name if user.profile else user.email

    return AssignmentSubmissionResponse(
        id=sub.id,
        assignment_id=sub.assignment_id,
        assignment_title=sub.assignment.title,
        student_id=sub.student_id,
        student_name=student_name,
        student_email=sub.student.email if sub.student else None,
        version_number=sub.version_number,
        repo_url=sub.repo_url,
        live_url=sub.live_url,
        notes=sub.notes,
        attachment_path=sub.attachment_path,
        status=sub.status,
        marks_obtained=float(sub.marks_obtained),
        max_marks=float(sub.assignment.max_marks),
        feedback=sub.feedback,
        graded_by=sub.graded_by,
        grader_name=grader_name,
        graded_at=sub.graded_at,
        submitted_at=sub.submitted_at,
    )


# ============================================================================
# 4. Student Assignment Lifecycle (Gated, Multi-Version Submissions)
# ============================================================================

def list_student_assignments(db: Session, course_slug: str, user: User) -> list[AssignmentResponse]:
    """Retrieve published assignments for enrolled students, attaching personal latest submission."""
    course = db.query(Course).filter(Course.slug == course_slug, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    verify_student_course_access(db, user, course.id)

    assignments = (
        db.query(Assignment)
        .options(joinedload(Assignment.section))
        .filter(
            Assignment.course_id == course.id,
            Assignment.approval_status == ApprovalStatus.APPROVED,
            Assignment.publish_status == PublishStatus.PUBLISHED,
            Assignment.deleted_at.is_(None),
        )
        .order_by(Assignment.due_date.asc())
        .all()
    )

    results = []
    for a in assignments:
        latest_sub = (
            db.query(AssignmentSubmission)
            .options(joinedload(AssignmentSubmission.grader).joinedload(User.profile))
            .filter(
                AssignmentSubmission.assignment_id == a.id,
                AssignmentSubmission.student_id == user.id,
            )
            .order_by(AssignmentSubmission.version_number.desc())
            .first()
        )

        sub_resp = None
        if latest_sub:
            g_name = latest_sub.grader.profile.full_name if latest_sub.grader and latest_sub.grader.profile else (
                latest_sub.grader.email if latest_sub.grader else None
            )
            sub_resp = AssignmentSubmissionResponse(
                id=latest_sub.id,
                assignment_id=latest_sub.assignment_id,
                assignment_title=a.title,
                student_id=user.id,
                student_name=user.profile.full_name if user.profile else user.email,
                student_email=user.email,
                version_number=latest_sub.version_number,
                repo_url=latest_sub.repo_url,
                live_url=latest_sub.live_url,
                notes=latest_sub.notes,
                attachment_path=latest_sub.attachment_path,
                status=latest_sub.status,
                marks_obtained=float(latest_sub.marks_obtained) if latest_sub.marks_obtained is not None else None,
                max_marks=float(a.max_marks),
                feedback=latest_sub.feedback,
                graded_by=latest_sub.graded_by,
                grader_name=g_name,
                graded_at=latest_sub.graded_at,
                submitted_at=latest_sub.submitted_at,
            )

        results.append(
            AssignmentResponse(
                id=a.id,
                course_id=a.course_id,
                section_id=a.section_id,
                section_title=a.section.title if a.section else None,
                title=a.title,
                slug=a.slug,
                brief=a.brief,
                deliverables_json=a.deliverables_json,
                rubric_json=a.rubric_json,
                due_date=a.due_date,
                max_marks=float(a.max_marks),
                pass_marks=float(a.pass_marks),
                approval_status=a.approval_status,
                publish_status=a.publish_status,
                created_at=a.created_at,
                my_latest_submission=sub_resp,
            )
        )
    return results


def submit_student_assignment(
    db: Session,
    assignment_id: int,
    data: AssignmentSubmissionCreate,
    user: User,
) -> AssignmentSubmissionResponse:
    """Submit practical deliverable links and notes, automatically incrementing version number."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id, Assignment.deleted_at.is_(None)).first()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    if not assignment.is_visible_to_students() and user.role not in [UserRole.ADMIN, UserRole.INSTRUCTOR]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This assignment is not currently open.")

    # Access gating: Unenrolled students are rejected with 403 Forbidden
    enrollment = verify_student_course_access(db, user, assignment.course_id)
    if not enrollment and user.role != UserRole.ADMIN:
        enrollment = db.query(Enrollment).filter(
            Enrollment.student_id == user.id, Enrollment.course_id == assignment.course_id
        ).first()

    enrollment_id = enrollment.id if enrollment else 1

    # Calculate version number
    prev_submissions = (
        db.query(func.count(AssignmentSubmission.id))
        .filter(
            AssignmentSubmission.assignment_id == assignment.id,
            AssignmentSubmission.student_id == user.id,
        )
        .scalar()
        or 0
    )

    now = get_utc_now()
    sub = AssignmentSubmission(
        assignment_id=assignment.id,
        student_id=user.id,
        enrollment_id=enrollment_id,
        version_number=prev_submissions + 1,
        repo_url=data.repo_url.strip() if data.repo_url else None,
        live_url=data.live_url.strip() if data.live_url else None,
        notes=data.notes.strip() if data.notes else None,
        attachment_path=data.attachment_path,
        status=SubmissionStatus.SUBMITTED,
        submitted_at=now,
    )
    db.add(sub)

    log_security_event(
        db,
        action="assignment_submitted",
        entity_type="assignment_submission",
        entity_id=assignment.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"version_number": sub.version_number, "repo_url": sub.repo_url},
    )
    db.commit()
    db.refresh(sub)

    student_name = user.profile.full_name if user.profile else user.email
    return AssignmentSubmissionResponse(
        id=sub.id,
        assignment_id=assignment.id,
        assignment_title=assignment.title,
        student_id=user.id,
        student_name=student_name,
        student_email=user.email,
        version_number=sub.version_number,
        repo_url=sub.repo_url,
        live_url=sub.live_url,
        notes=sub.notes,
        attachment_path=sub.attachment_path,
        status=sub.status,
        marks_obtained=None,
        max_marks=float(assignment.max_marks),
        feedback=None,
        graded_by=None,
        grader_name=None,
        graded_at=None,
        submitted_at=sub.submitted_at,
    )
