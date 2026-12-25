"""
Authentication Routes Module
Endpoints:
- POST /api/v1/auth/register
- POST /api/v1/auth/login
- GET  /api/v1/auth/me
"""

from fastapi import APIRouter, Depends, Response, status
from sqlmodel.ext.asyncio.session import AsyncSession
from app.core.config import settings
from app.database.sql import get_async_session
from app.dependencies.auth import get_current_user
from app.schemas.auth import (
    ChangePasswordRequest,
    OtpVerificationResponse,
    ResendOtpRequest,
    SendOtpRequest,
    StandardResponse,
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
    VerifyOtpRequest,
)
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    register_new_user,
    update_user_profile,
)
from app.services.otp_service import create_and_send_otp, verify_otp

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[UserResponse],
    summary="Register a new user account",
    description="Registers a new user with full name, normalized unique email, and Argon2-hashed password, and dispatches initial OTP verification code.",
)
async def register(
    payload: UserRegister,
    db: AsyncSession = Depends(get_async_session),
):
    created_user = await register_new_user(db, payload)
    # Auto-dispatch email verification OTP
    await create_and_send_otp(db, email=payload.email, purpose="email_verification")

    return StandardResponse[UserResponse](
        success=True,
        message="User account registered successfully. A 6-digit verification code has been dispatched to your email.",
        data=created_user,
    )


@router.post(
    "/send-otp",
    status_code=status.HTTP_200_OK,
    summary="Request a new 6-digit verification OTP",
    description="Generates and dispatches a 6-digit one-time password to the requested email address.",
)
async def send_otp_endpoint(
    payload: SendOtpRequest,
    db: AsyncSession = Depends(get_async_session),
):
    otp_data = await create_and_send_otp(db, email=payload.email, purpose=payload.purpose)
    return StandardResponse[dict](
        success=True,
        message=f"Verification code sent to {payload.email}.",
        data=otp_data,
    )


@router.post(
    "/verify-otp",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[OtpVerificationResponse],
    summary="Verify 6-digit OTP code",
    description="Validates the submitted OTP against active database records and marks email as verified.",
)
async def verify_otp_endpoint(
    payload: VerifyOtpRequest,
    response: Response,
    db: AsyncSession = Depends(get_async_session),
):
    verification_result = await verify_otp(
        db,
        email=payload.email,
        otp_code=payload.otp_code,
        purpose=payload.purpose,
    )

    # If verification returned an access token, set HttpOnly cookie
    if verification_result.access_token:
        max_age_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        response.set_cookie(
            key="access_token",
            value=verification_result.access_token,
            max_age=max_age_seconds,
            httponly=True,
            samesite="lax",
            secure=False,
            path="/",
        )

    return StandardResponse[OtpVerificationResponse](
        success=True,
        message="Email verified successfully. Welcome to Shikhbe Shobai LMS!",
        data=verification_result,
    )


@router.post(
    "/resend-otp",
    status_code=status.HTTP_200_OK,
    summary="Resend 6-digit OTP code",
    description="Re-dispatches a fresh 6-digit verification code with spam cooldown enforcement.",
)
async def resend_otp_endpoint(
    payload: ResendOtpRequest,
    db: AsyncSession = Depends(get_async_session),
):
    otp_data = await create_and_send_otp(db, email=payload.email, purpose=payload.purpose)
    return StandardResponse[dict](
        success=True,
        message="A new 6-digit verification code has been dispatched to your email.",
        data=otp_data,
    )


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[TokenResponse],
    summary="Authenticate user and obtain JWT token",
    description="Authenticates user credentials and issues a signed JWT access token and HttpOnly cookie.",
)
async def login(
    payload: UserLogin,
    response: Response,
    db: AsyncSession = Depends(get_async_session),
):
    token_response = await authenticate_user(db, payload)

    # Secure HttpOnly cookie for seamless frontend session persistence
    max_age_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    response.set_cookie(
        key="access_token",
        value=token_response.access_token,
        max_age=max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=False,  # Set to True in production HTTPS environments
        path="/",
    )

    return StandardResponse[TokenResponse](
        success=True,
        message="Authentication successful. Welcome back!",
        data=token_response,
    )


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[UserResponse],
    summary="Get current authenticated user profile",
    description="Retrieves the authenticated user's profile using the provided JWT access token.",
)
async def get_me(
    current_user: UserResponse = Depends(get_current_user),
):
    return StandardResponse[UserResponse](
        success=True,
        message="Current user profile retrieved successfully.",
        data=current_user,
    )


@router.put(
    "/me",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[UserResponse],
    summary="Update current authenticated user profile",
)
async def update_me(
    payload: UserProfileUpdate,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    updated_user = await update_user_profile(db, user_id=current_user.id, payload=payload)
    return StandardResponse[UserResponse](
        success=True,
        message="Profile updated successfully.",
        data=updated_user,
    )


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    summary="Change authenticated user's password",
)
async def change_password_endpoint(
    payload: ChangePasswordRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    await change_user_password(db, user_id=current_user.id, payload=payload)
    return StandardResponse[dict](
        success=True,
        message="Password updated successfully.",
        data=None,
    )
