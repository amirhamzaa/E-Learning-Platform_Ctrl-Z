"""User profile management endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User, UserProfile
from app.schemas.user import UpdateProfileRequest, UserDetailResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
) -> UserDetailResponse:
    """Return profile and identity details of the authenticated caller."""
    return current_user


@router.patch(
    "/me",
    response_model=UserDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update own user profile",
)
def update_my_profile(
    data: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserDetailResponse:
    """Update editable profile fields for the authenticated caller.
    
    Role, email, status, and permissions cannot be altered via this endpoint.
    """
    profile = current_user.profile
    if not profile:
        profile = UserProfile(user_id=current_user.id, full_name=current_user.public_code)
        db.add(profile)
        db.flush()

    update_dict = data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        if value is not None:
            setattr(profile, field, value)

    db.commit()
    db.refresh(current_user)
    return current_user
