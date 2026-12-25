"""API endpoints for Instructor & Admin Quiz and Assignment Management (Phase 5).

Enforces:
- Instructor Course Access: Instructors must be actively assigned to the course.
- Admins possess full platform access.
- Question management, option configuration, and grading workflows.
"""

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_client_user_agent,
    get_db,
    require_instructor,
)
from app.models.user import User
from app.schemas.assessment import (
    AssignmentCreate,
    AssignmentGradeRequest,
    AssignmentSubmissionResponse,
    AssignmentUpdate,
    QuizCreate,
    QuizDetailResponse,
    QuizQuestionAdminResponse,
    QuizQuestionCreate,
    QuizQuestionUpdate,
    QuizUpdate,
)
from app.schemas.common import MessageResponse
from app.services.assessment import (
    add_quiz_question,
    create_assignment,
    create_quiz,
    delete_assignment,
    delete_quiz,
    delete_quiz_question,
    get_quiz_admin_detail,
    grade_assignment_submission,
    list_assignment_submissions_instructor,
    list_course_assignments_instructor,
    list_course_quizzes_instructor,
    update_assignment,
    update_quiz,
    update_quiz_question,
)

router = APIRouter(prefix="/instructor", tags=["Instructor Assessment Management"])


# ============================================================================
# Quizzes Management
# ============================================================================

@router.post(
    "/courses/{course_id}/quizzes",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new quiz in a course",
)
def handle_create_quiz(
    course_id: int,
    payload: QuizCreate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a new quiz with optional questions."""
    quiz = create_quiz(
        db,
        course_id=course_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": quiz.id,
        "course_id": quiz.course_id,
        "title": quiz.title,
        "slug": quiz.slug,
        "duration_minutes": quiz.duration_minutes,
        "total_marks": float(quiz.total_marks),
        "approval_status": quiz.approval_status.value,
        "publish_status": quiz.publish_status.value,
    }


@router.get(
    "/courses/{course_id}/quizzes",
    status_code=status.HTTP_200_OK,
    summary="List all course quizzes for instructors",
)
def handle_list_course_quizzes(
    course_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """List quizzes including drafts and submission counts."""
    return list_course_quizzes_instructor(db, course_id=course_id, user=current_user)


@router.get(
    "/quizzes/{quiz_id}",
    response_model=QuizDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full quiz details with questions for editing",
)
def handle_get_quiz_detail(
    quiz_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> QuizDetailResponse:
    """Retrieve quiz metadata and question hierarchy."""
    return get_quiz_admin_detail(db, quiz_id=quiz_id, user=current_user)


@router.put(
    "/quizzes/{quiz_id}",
    status_code=status.HTTP_200_OK,
    summary="Update quiz parameters or publish status",
)
def handle_update_quiz(
    quiz_id: int,
    payload: QuizUpdate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update quiz metadata, duration, passing threshold, or publish state."""
    quiz = update_quiz(
        db,
        quiz_id=quiz_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": quiz.id,
        "title": quiz.title,
        "slug": quiz.slug,
        "approval_status": quiz.approval_status.value,
        "publish_status": quiz.publish_status.value,
    }


@router.delete(
    "/quizzes/{quiz_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete a quiz",
)
def handle_delete_quiz(
    quiz_id: int,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft delete quiz while preserving audit trails."""
    delete_quiz(
        db,
        quiz_id=quiz_id,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(message="Quiz deleted successfully.")


@router.post(
    "/quizzes/{quiz_id}/questions",
    status_code=status.HTTP_201_CREATED,
    summary="Add a question to a quiz",
)
def handle_add_question(
    quiz_id: int,
    payload: QuizQuestionCreate,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Add a question with choices and answer key."""
    q = add_quiz_question(db, quiz_id=quiz_id, data=payload, user=current_user)
    return {
        "id": q.id,
        "quiz_id": q.quiz_id,
        "question_number": q.question_number,
        "question_text": q.question_text,
        "points": float(q.points),
    }


@router.put(
    "/questions/{question_id}",
    status_code=status.HTTP_200_OK,
    summary="Update a question in a quiz",
)
def handle_update_question(
    question_id: int,
    payload: QuizQuestionUpdate,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Modify question prompt, points, or choices."""
    q = update_quiz_question(db, question_id=question_id, data=payload, user=current_user)
    return {
        "id": q.id,
        "question_number": q.question_number,
        "question_text": q.question_text,
        "points": float(q.points),
    }


@router.delete(
    "/questions/{question_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a question from a quiz",
)
def handle_delete_question(
    question_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Remove a question and adjust total marks."""
    delete_quiz_question(db, question_id=question_id, user=current_user)
    return MessageResponse(message="Question deleted successfully.")


# ============================================================================
# Assignments Management
# ============================================================================

@router.post(
    "/courses/{course_id}/assignments",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new assignment in a course",
)
def handle_create_assignment(
    course_id: int,
    payload: AssignmentCreate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a practical graded assignment with brief and rubric."""
    assignment = create_assignment(
        db,
        course_id=course_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": assignment.id,
        "course_id": assignment.course_id,
        "title": assignment.title,
        "slug": assignment.slug,
        "max_marks": float(assignment.max_marks),
        "due_date": assignment.due_date.isoformat(),
        "approval_status": assignment.approval_status.value,
        "publish_status": assignment.publish_status.value,
    }


@router.get(
    "/courses/{course_id}/assignments",
    status_code=status.HTTP_200_OK,
    summary="List course assignments for instructors",
)
def handle_list_course_assignments(
    course_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """List assignments with submission counts."""
    return list_course_assignments_instructor(db, course_id=course_id, user=current_user)


@router.put(
    "/assignments/{assignment_id}",
    status_code=status.HTTP_200_OK,
    summary="Update assignment details",
)
def handle_update_assignment(
    assignment_id: int,
    payload: AssignmentUpdate,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update title, brief, rubric, due date, or publish status."""
    a = update_assignment(
        db,
        assignment_id=assignment_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return {
        "id": a.id,
        "title": a.title,
        "slug": a.slug,
        "approval_status": a.approval_status.value,
        "publish_status": a.publish_status.value,
    }


@router.delete(
    "/assignments/{assignment_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Soft-delete an assignment",
)
def handle_delete_assignment(
    assignment_id: int,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Soft delete an assignment."""
    delete_assignment(
        db,
        assignment_id=assignment_id,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    return MessageResponse(message="Assignment deleted successfully.")


@router.get(
    "/assignments/{assignment_id}/submissions",
    response_model=list[AssignmentSubmissionResponse],
    status_code=status.HTTP_200_OK,
    summary="List student submissions for an assignment",
)
def handle_list_submissions(
    assignment_id: int,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> list[AssignmentSubmissionResponse]:
    """List student project links and notes for grading."""
    return list_assignment_submissions_instructor(db, assignment_id=assignment_id, user=current_user)


@router.post(
    "/submissions/{submission_id}/grade",
    response_model=AssignmentSubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Grade a student submission",
)
def handle_grade_submission(
    submission_id: int,
    payload: AssignmentGradeRequest,
    request: Request,
    current_user: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> AssignmentSubmissionResponse:
    """Assign marks and feedback to student deliverable."""
    return grade_assignment_submission(
        db,
        submission_id=submission_id,
        data=payload,
        user=current_user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
