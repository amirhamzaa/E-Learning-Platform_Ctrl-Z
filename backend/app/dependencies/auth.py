"""
Authentication Dependency Module
Extracts and validates JWT credentials from Authorization headers or HttpOnly cookies
"""

from typing import Optional
from fastapi import Cookie, Depends, Header, HTTPException, status
import jwt
from sqlmodel.ext.asyncio.session import AsyncSession
from app.core.security import decode_access_token
from app.database.sql import get_async_session
from app.schemas.auth import UserResponse
from app.services.auth_service import get_user_by_id


async def get_current_user(
    authorization: Optional[str] = Header(None, description="Bearer <token> format"),
    access_token: Optional[str] = Cookie(None, description="HttpOnly cookie token"),
    session: AsyncSession = Depends(get_async_session),
) -> UserResponse:
    """Dependency that resolves and validates the authenticated user from the active request."""
    raw_token: Optional[str] = None

    if authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            raw_token = parts[1]
        elif len(parts) == 1:
            raw_token = parts[0]
    elif access_token:
        raw_token = access_token

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing. Please provide a valid Bearer token or sign in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(raw_token)
        user_id: Optional[str] = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload: missing subject identifier.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please log in again to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Fetch user from database
    try:
        user = await get_user_by_id(session, user_id=user_id)
        return user
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unable to authenticate user: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
