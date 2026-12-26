"""API endpoints for Student Practical Assignments & Project Submissions (Phase 5).

Enforces:
- Enrollment Verification: Student must be actively enrolled in the course.
- Assignments are only visible when approved and published.
- Multi-version submissions: students can submit multiple revisions, incrementing version numbers.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    require_student_or_higher,
)
from app.models.user import User
from app.schemas.assessment import (
    AssignmentResponse,
    AssignmentSubmissionCreate,
    AssignmentSubmissionResponse,
)
from app.services.assessment import (
    list_student_assignments,
    submit_student_assignment,
)

router = APIRouter(tags=["Assignments"])


@router.get(
    "/courses/{slug}/assignments",
    response_model=list[AssignmentResponse],
    status_code=status.HTTP_200_OK,
    summary="List assignments for an enrolled student",
)
def get_student_course_assignments(
    slug: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> list[AssignmentResponse]:
    """Retrieve published assignments in a course, including the student's latest submission and grading status.
    
    Unenrolled students receive HTTP 403 Forbidden.
    """
    return list_student_assignments(db, course_slug=slug, user=current_user)


@router.post(
    "/assignments/{assignment_id}/submit",
    response_model=AssignmentSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit practical assignment deliverables",
)
def submit_assignment(
    assignment_id: int,
    payload: AssignmentSubmissionCreate,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> AssignmentSubmissionResponse:
    """Submit project repository, live deployment links, and notes.
    
    Submissions support iterative revision with automatic version tracking.
    """
    return submit_student_assignment(db, assignment_id=assignment_id, data=payload, user=current_user)
