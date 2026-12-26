"""Authentication endpoints: register, login, refresh, logout, verification, password recovery."""

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_client_user_agent,
    get_current_user,
    get_db,
)
from app.core.config import settings
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserBriefResponse,
    VerifyEmailRequest,
)
from app.services.auth import (
    authenticate_user,
    change_user_password,
    create_user_session,
    register_student,
    request_password_reset,
    resend_verification_code,
    reset_password_with_code,
    revoke_all_user_sessions,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_email_code,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    """Set secure HttpOnly cookie for refresh token."""
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Clear refresh token HttpOnly cookie on logout."""
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


@router.post(
    "/register",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
)
def register(
    data: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Create a new Student account. Registration is strictly scoped to the Student role."""
    user, otp_code = register_student(
        db,
        data=data,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    detail_payload = {
        "public_code": user.public_code,
        "email": user.email,
        "role": user.role.value,
        "status": user.status.value,
    }
    if settings.DEBUG:
        detail_payload["dev_code"] = otp_code

    return MessageResponse(
        success=True,
        message=(
            f"Account created successfully for {user.email}. "
            f"A 6-digit verification code has been dispatched."
        ),
        detail=detail_payload,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate and receive JWT access & refresh tokens",
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify email and password and issue JWT access token and refresh token."""
    user = authenticate_user(
        db,
        email=data.email,
        password=data.password,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    access_token, raw_refresh = create_user_session(
        db,
        user=user,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    _set_refresh_cookie(response, raw_refresh)

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserBriefResponse(
            id=user.id,
            public_code=user.public_code,
            email=user.email,
            role=user.role.value,
            status=user.status.value,
            full_name=user.profile.full_name if user.profile else user.public_code,
            avatar_path=user.profile.avatar_path if user.profile else None,
            email_verified=user.is_verified(),
        ),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token and issue fresh access token",
)
def refresh_token(
    request: Request,
    response: Response,
    data: RefreshTokenRequest | None = None,
    db: Session = Depends(get_db),
    cookie_token: str | None = Cookie(None, alias=settings.REFRESH_COOKIE_NAME),
) -> TokenResponse:
    """Exchange a valid refresh token for a new access token and rotated refresh token."""
    raw_token = (data.refresh_token if data and data.refresh_token else None) or cookie_token
    if not raw_token:
        response.status_code = status.HTTP_401_UNAUTHORIZED
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is required via request body or cookie.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user, new_access, new_refresh = rotate_refresh_token(
        db,
        raw_refresh_token=raw_token,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    _set_refresh_cookie(response, new_refresh)

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserBriefResponse(
            id=user.id,
            public_code=user.public_code,
            email=user.email,
            role=user.role.value,
            status=user.status.value,
            full_name=user.profile.full_name if user.profile else user.public_code,
            avatar_path=user.profile.avatar_path if user.profile else None,
            email_verified=user.is_verified(),
        ),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke current refresh token and log out",
)
def logout(
    request: Request,
    response: Response,
    data: RefreshTokenRequest | None = None,
    db: Session = Depends(get_db),
    cookie_token: str | None = Cookie(None, alias=settings.REFRESH_COOKIE_NAME),
) -> MessageResponse:
    """Revoke the current refresh token and clear the refresh cookie."""
    raw_token = (data.refresh_token if data and data.refresh_token else None) or cookie_token
    if raw_token:
        revoke_refresh_token(
            db,
            raw_refresh_token=raw_token,
            ip_address=get_client_ip(request),
            user_agent=get_client_user_agent(request),
        )

    _clear_refresh_cookie(response)
    return MessageResponse(
        success=True,
        message="Logged out successfully. Refresh session revoked.",
    )


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke all active refresh sessions across all devices",
)
def logout_all_sessions(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke all active refresh sessions for the authenticated user across all devices."""
    count = revoke_all_user_sessions(
        db,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    _clear_refresh_cookie(response)

    return MessageResponse(
        success=True,
        message=f"All {count} active device sessions have been revoked.",
    )


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify email using 6-digit OTP code",
)
def verify_email(
    data: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Validate 6-digit verification code and activate the user account."""
    user = verify_email_code(
        db,
        email=data.email,
        code=data.code,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    return MessageResponse(
        success=True,
        message=f"Email address {user.email} has been verified successfully. Account is now active.",
        detail={
            "email": user.email,
            "status": user.status.value,
            "verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
        },
    )


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Resend 6-digit verification OTP",
)
def resend_verification(
    data: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Dispatch a fresh verification code to unverified account."""
    resend_verification_code(
        db,
        email=data.email,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    return MessageResponse(
        success=True,
        message="If this account is registered and unverified, a fresh verification code has been dispatched.",
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Request a 6-digit password reset code",
)
def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Request password reset code. Does not reveal whether the email exists."""
    request_password_reset(
        db,
        email=data.email,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    return MessageResponse(
        success=True,
        message="If an account with this email address exists, password reset instructions have been sent.",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset password using 6-digit reset code",
)
def reset_password(
    data: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Reset password and invalidate all active device sessions."""
    user = reset_password_with_code(
        db,
        email=data.email,
        code=data.code,
        new_password=data.new_password,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    _clear_refresh_cookie(response)

    return MessageResponse(
        success=True,
        message=f"Password has been reset successfully for {user.email}. All sessions have been logged out.",
    )


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change authenticated user password",
)
def change_password(
    data: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Change password for current authenticated user and invalidate other sessions."""
    change_user_password(
        db,
        user=current_user,
        current_password=data.current_password,
        new_password=data.new_password,
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )
    _clear_refresh_cookie(response)

    return MessageResponse(
        success=True,
        message="Password changed successfully. Please log in again with your new password.",
    )
