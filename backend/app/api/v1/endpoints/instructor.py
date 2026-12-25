"""Instructor role verification and workspace endpoints."""

from fastapi import APIRouter, Depends, status

from app.api.deps import require_instructor
from app.models.user import User

router = APIRouter(prefix="/instructor", tags=["Instructor"])


@router.get(
    "/workspace",
    status_code=status.HTTP_200_OK,
    summary="Access instructor workspace (Instructor & Admin only)",
)
def get_instructor_workspace(
    current_instructor: User = Depends(require_instructor),
) -> dict[str, str | int]:
    """Verify instructor role access.
    
    Students attempting to access this endpoint receive 403 Forbidden.
    """
    return {
        "status": "authorized",
        "role": current_instructor.role.value,
        "public_code": current_instructor.public_code,
        "email": current_instructor.email,
        "message": "Instructor workspace access granted.",
    }
