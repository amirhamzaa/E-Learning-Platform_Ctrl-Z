"""Pydantic schemas for Quizzes, Questions, Attempts, and Assignments (Phase 5)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.assessment import AssessmentType, AttemptStatus, SubmissionStatus
from app.models.course import ApprovalStatus, PublishStatus


# ============================================================================
# Quiz Option Schemas
# ============================================================================

class QuizOptionBase(BaseModel):
    option_letter: str = Field(..., max_length=10, examples=["A"])
    option_text: str = Field(..., examples=["React is a JavaScript library for building user interfaces."])


class QuizOptionCreate(QuizOptionBase):
    is_correct: bool = Field(default=False)


class QuizOptionResponse(QuizOptionBase):
    """Option presented to students (omits `is_correct` to prevent cheating)."""

    model_config = ConfigDict(from_attributes=True)
    id: int


class QuizOptionAdminResponse(QuizOptionBase):
    """Option with correct answer key for instructors and scoring feedback."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    is_correct: bool


# ============================================================================
# Quiz Question Schemas
# ============================================================================

class QuizQuestionBase(BaseModel):
    question_number: int = Field(..., ge=1, examples=[1])
    question_text: str = Field(..., min_length=3, examples=["What is the primary role of useState hook in React?"])
    code_snippet: str | None = Field(default=None, examples=["const [count, setCount] = useState(0);"])
    code_language: str | None = Field(default=None, max_length=50, examples=["javascript"])
    question_type: str = Field(default="single_choice", max_length=50)
    points: float = Field(default=2.00, ge=0.0)
    explanation: str | None = Field(default=None, examples=["useState declares a state variable that persists across re-renders."])
    sort_order: int = Field(default=1, ge=1)


class QuizQuestionCreate(QuizQuestionBase):
    options: list[QuizOptionCreate] = Field(..., min_length=2)


class QuizQuestionUpdate(BaseModel):
    question_number: int | None = None
    question_text: str | None = None
    code_snippet: str | None = None
    code_language: str | None = None
    question_type: str | None = None
    points: float | None = None
    explanation: str | None = None
    sort_order: int | None = None
    options: list[QuizOptionCreate] | None = None


class QuizQuestionResponse(BaseModel):
    """Question rendered for student examination session (options have no `is_correct`)."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    question_number: int
    question_text: str
    code_snippet: str | None = None
    code_language: str | None = None
    question_type: str
    points: float
    sort_order: int
    options: list[QuizOptionResponse] = []


class QuizQuestionAdminResponse(BaseModel):
    """Full question details with answer keys and explanations."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    quiz_id: int
    question_number: int
    question_text: str
    code_snippet: str | None = None
    code_language: str | None = None
    question_type: str
    points: float
    explanation: str | None = None
    sort_order: int
    options: list[QuizOptionAdminResponse] = []


# ============================================================================
# Quiz Schemas
# ============================================================================

class QuizBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255, examples=["Module 3: JavaScript & DOM Mastery Quiz"])
    slug: str | None = Field(default=None, max_length=255)
    description: str | None = None
    instructions: str | None = Field(
        default=None,
        examples=["You have 25 minutes to complete 15 questions. Passing threshold is 70%."],
    )
    duration_minutes: int = Field(default=25, ge=1, le=240)
    total_marks: float = Field(default=30.00, ge=1.0)
    passing_percentage: float = Field(default=70.00, ge=0.0, le=100.0)
    max_retakes: int = Field(default=3, ge=1, le=10)


class QuizCreate(QuizBase):
    section_id: int | None = None
    questions: list[QuizQuestionCreate] = []


class QuizUpdate(BaseModel):
    title: str | None = None
    slug: str | None = None
    description: str | None = None
    instructions: str | None = None
    duration_minutes: int | None = None
    total_marks: float | None = None
    passing_percentage: float | None = None
    max_retakes: int | None = None
    section_id: int | None = None
    approval_status: ApprovalStatus | None = None
    publish_status: PublishStatus | None = None


class QuizSummaryResponse(BaseModel):
    """Course-level quiz card information."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    section_id: int | None = None
    section_title: str | None = None
    title: str
    slug: str
    description: str | None = None
    instructions: str | None = None
    duration_minutes: int
    total_marks: float
    passing_percentage: float
    max_retakes: int
    questions_count: int = 0
    attempts_count: int = 0
    best_percentage: float | None = None
    is_passed: bool = False
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    created_at: datetime


class QuizDetailResponse(QuizSummaryResponse):
    """Detailed view including question list for preview / study."""

    questions: list[QuizQuestionResponse] = []


class QuizStartResponse(BaseModel):
    """Response returned when a student starts a quiz exam attempt."""

    attempt_id: int
    quiz_id: int
    quiz_title: str
    duration_minutes: int
    total_marks: float
    total_questions: int
    attempt_number: int
    max_retakes: int
    started_at: datetime
    expires_at: datetime
    questions: list[QuizQuestionResponse]


# ============================================================================
# Quiz Attempt & Answer Schemas
# ============================================================================

class QuizAnswerSubmitRequest(BaseModel):
    """Record or update student's selected choice for a question during exam."""

    question_id: int
    selected_option_id: int | None = None
    is_flagged: bool = False


class QuizSubmitRequest(BaseModel):
    """Final hand-in of the quiz attempt."""

    time_spent_seconds: int = Field(default=0, ge=0)
    answers: list[QuizAnswerSubmitRequest] | None = None


class QuizAttemptAnswerResponse(BaseModel):
    question_id: int
    question_number: int
    question_text: str
    code_snippet: str | None = None
    selected_option_id: int | None = None
    selected_option_letter: str | None = None
    correct_option_id: int | None = None
    correct_option_letter: str | None = None
    is_correct: bool
    points_awarded: float
    explanation: str | None = None


class QuizResultResponse(BaseModel):
    """Comprehensive exam score report returned after submission."""

    attempt_id: int
    quiz_id: int
    quiz_title: str
    student_id: int
    attempt_number: int
    status: AttemptStatus
    total_questions: int
    answered_count: int
    correct_answers_count: int
    marks_obtained: float
    total_marks: float
    percentage: float
    passing_percentage: float
    is_passed: bool
    started_at: datetime
    submitted_at: datetime | None = None
    time_spent_seconds: int
    retakes_remaining: int
    answers: list[QuizAttemptAnswerResponse] = []


# ============================================================================
# Assignment Schemas
# ============================================================================

class AssignmentBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255, examples=["Milestone Project: Full-Stack E-Commerce Dashboard"])
    slug: str | None = Field(default=None, max_length=255)
    brief: str = Field(..., min_length=10, examples=["Build a responsive admin dashboard with CRUD operations and chart visualizer."])
    deliverables_json: dict[str, Any] | list[Any] | None = None
    rubric_json: dict[str, Any] | list[Any] | None = None
    due_date: datetime
    max_marks: float = Field(default=100.00, ge=1.0)
    pass_marks: float = Field(default=50.00, ge=0.0)


class AssignmentCreate(AssignmentBase):
    section_id: int | None = None


class AssignmentUpdate(BaseModel):
    title: str | None = None
    slug: str | None = None
    brief: str | None = None
    deliverables_json: dict[str, Any] | list[Any] | None = None
    rubric_json: dict[str, Any] | list[Any] | None = None
    due_date: datetime | None = None
    max_marks: float | None = None
    pass_marks: float | None = None
    section_id: int | None = None
    approval_status: ApprovalStatus | None = None
    publish_status: PublishStatus | None = None


class AssignmentSubmissionCreate(BaseModel):
    """Student submits project deliverable links, notes, or file upload."""

    repo_url: str | None = Field(default=None, max_length=500, examples=["https://github.com/student/ecom-dashboard"])
    live_url: str | None = Field(default=None, max_length=500, examples=["https://ecom-dashboard.vercel.app"])
    notes: str | None = Field(default=None, examples=["Completed all 5 core user stories and added dark mode bonus."])
    attachment_path: str | None = Field(default=None, max_length=500)


class AssignmentGradeRequest(BaseModel):
    """Instructor or Admin grades an assignment submission."""

    marks_obtained: float = Field(..., ge=0.0)
    feedback: str | None = Field(default=None, examples=["Excellent folder structure, cleanly decoupled state logic. Approved."])
    status: SubmissionStatus = Field(default=SubmissionStatus.GRADED)


class AssignmentSubmissionResponse(BaseModel):
    """Student submission review details."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    assignment_id: int
    assignment_title: str | None = None
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    version_number: int
    repo_url: str | None = None
    live_url: str | None = None
    notes: str | None = None
    attachment_path: str | None = None
    status: SubmissionStatus
    marks_obtained: float | None = None
    max_marks: float | None = None
    feedback: str | None = None
    graded_by: int | None = None
    grader_name: str | None = None
    graded_at: datetime | None = None
    submitted_at: datetime


class AssignmentResponse(BaseModel):
    """Assignment details with student's submission status if enrolled."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    section_id: int | None = None
    section_title: str | None = None
    title: str
    slug: str
    brief: str
    deliverables_json: dict[str, Any] | list[Any] | None = None
    rubric_json: dict[str, Any] | list[Any] | None = None
    due_date: datetime
    max_marks: float
    pass_marks: float
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    created_at: datetime
    my_latest_submission: AssignmentSubmissionResponse | None = None
