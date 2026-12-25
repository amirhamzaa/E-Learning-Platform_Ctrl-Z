"""API endpoints for Student Quizzes, Timed Attempts & Automated Scoring (Phase 5).

Enforces:
- Enrollment Verification: Student must be actively enrolled in the course.
- Quizzes are only accessible when approved and published.
- Timed sessions: attempts track duration and expire after the allotted time.
- Automated evaluation: answers are evaluated on submit and return score reports.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    get_db,
    require_student_or_higher,
)
from app.models.user import User
from app.schemas.assessment import (
    QuizAnswerSubmitRequest,
    QuizResultResponse,
    QuizStartResponse,
    QuizSubmitRequest,
    QuizSummaryResponse,
)
from app.schemas.common import MessageResponse
from app.services.assessment import (
    get_quiz_result,
    list_student_quizzes,
    record_quiz_answer,
    start_quiz_attempt,
    submit_quiz_attempt,
)

router = APIRouter(tags=["Quizzes"])


@router.get(
    "/courses/{slug}/quizzes",
    response_model=list[QuizSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List available quizzes for an enrolled student",
)
def get_student_course_quizzes(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> list[QuizSummaryResponse]:
    """Retrieve published quizzes in a course with personal progress and score records.
    
    Unenrolled students receive HTTP 403 Forbidden.
    """
    return list_student_quizzes(db, course_slug=slug, user=current_user)


@router.post(
    "/quizzes/{quiz_id}/start",
    response_model=QuizStartResponse,
    status_code=status.HTTP_200_OK,
    summary="Start a new timed quiz exam attempt",
)
def start_quiz(
    quiz_id: int,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> QuizStartResponse:
    """Start an examination session for the quiz.
    
    - Enforces retake limits.
    - Questions and options are returned without revealing correct answers.
    - Timed session expires after quiz duration.
    """
    return start_quiz_attempt(db, quiz_id=quiz_id, user=current_user)


@router.post(
    "/attempts/{attempt_id}/answer",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Record or update question answer during exam",
)
def record_answer(
    attempt_id: int,
    payload: QuizAnswerSubmitRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Save selected option for a question in an in-progress attempt."""
    record_quiz_answer(db, attempt_id=attempt_id, data=payload, user=current_user)
    return MessageResponse(message="Answer saved successfully.")


@router.post(
    "/attempts/{attempt_id}/submit",
    response_model=QuizResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Finalize and submit quiz for automatic grading",
)
def submit_attempt(
    attempt_id: int,
    payload: QuizSubmitRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> QuizResultResponse:
    """Submit exam attempt, compute marks, percentage, and pass/fail status."""
    return submit_quiz_attempt(db, attempt_id=attempt_id, data=payload, user=current_user)


@router.get(
    "/attempts/{attempt_id}/result",
    response_model=QuizResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Get complete scorecard and question review",
)
def get_result(
    attempt_id: int,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> QuizResultResponse:
    """View scorecard, correct answers, and educational explanations."""
    return get_quiz_result(db, attempt_id=attempt_id, user=current_user)
