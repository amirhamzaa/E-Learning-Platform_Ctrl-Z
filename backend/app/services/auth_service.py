"""Authentication Business Logic Service (MySQL version)
Handles user registration, credential verification, and token issuance using SQLModel.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.database.sql import User
from app.schemas.auth import (
    ChangePasswordRequest,
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
)


async def register_new_user(session: AsyncSession, payload: UserRegister) -> UserResponse:
    """Register a new user account with hashed password and unique normalized email."""
    email_clean = payload.email.strip().lower()

    # Verify email uniqueness
    stmt = select(User).where(User.email == email_clean)
    result = await session.exec(stmt)
    if result.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please sign in or use a different email.",
        )

    hashed_password = get_password_hash(payload.password)
    now = datetime.now(timezone.utc)

    user = User(
        full_name=payload.full_name,
        email=email_clean,
        hashed_password=hashed_password,
        role="user",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return UserResponse.from_orm(user)


async def authenticate_user(session: AsyncSession, payload: UserLogin) -> TokenResponse:
    """Authenticate a user via email and password, returning JWT access token and profile info."""
    email_clean = payload.email.strip().lower()
    stmt = select(User).where(User.email == email_clean)
    result = await session.exec(stmt)
    user = result.first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please verify your credentials and try again.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact support@shikhbeshobai.com.",
        )

    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"email": user.email, "role": user.role},
    )

    user_response = UserResponse.from_orm(user)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_response,
    )


async def get_user_by_id(session: AsyncSession, user_id: str) -> UserResponse:
    """Retrieve an active user by their database ID."""
    try:
        uid = int(user_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")
    stmt = select(User).where(User.id == uid)
    result = await session.exec(stmt)
    user = result.first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")
    return UserResponse.from_orm(user)


async def update_user_profile(
    session: AsyncSession, user_id: str, payload: UserProfileUpdate
) -> UserResponse:
    """Update authenticated user's profile fields."""
    try:
        uid = int(user_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    user = (await session.exec(select(User).where(User.id == uid))).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(user, field, value)

    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return UserResponse.from_orm(user)


async def change_user_password(
    session: AsyncSession, user_id: str, payload: ChangePasswordRequest
) -> None:
    """Verify current password and update to a new hashed password."""
    try:
        uid = int(user_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    user = (await session.exec(select(User).where(User.id == uid))).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.hashed_password = get_password_hash(payload.new_password)
    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    await session.commit()
