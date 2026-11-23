"""OTP Generation, Storage & Verification Service (MySQL version)
Manages 6‑digit one‑time passwords for email verification and password resets using SQLModel.
"""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlmodel import select, delete
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token
from app.database.sql import OTPCode, User
from app.schemas.auth import OtpVerificationResponse, UserResponse
from app.services.email_service import send_otp_email


def generate_secure_otp() -> str:
    """Generate a cryptographically secure 6‑digit numeric OTP."""
    return f"{secrets.randbelow(900000) + 100000}"


async def create_and_send_otp(session: AsyncSession, email: str, purpose: str = "email_verification") -> dict:
    """Generate a new OTP, store it in MySQL, and send it via email.
    Enforces a cooldown per email/purpose.
    """
    email_clean = email.strip().lower()
    now = datetime.now(timezone.utc)

    # Cooldown check – find most recent OTP for this email/purpose
    stmt = select(OTPCode).where(OTPCode.email == email_clean, OTPCode.purpose == purpose).order_by(OTPCode.created_at.desc())
    result = await session.exec(stmt)
    last_otp = result.first()
    if last_otp:
        elapsed = (now - last_otp.created_at).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            remaining = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {remaining} seconds before requesting a new verification code.",
            )

    otp_code = generate_secure_otp()
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    otp_record = OTPCode(
        email=email_clean,
        code=otp_code,
        expires_at=expires_at,
        created_at=now,
    )
    session.add(otp_record)
    await session.commit()

    # Dispatch email
    send_otp_email(email_clean, otp_code, purpose)

    return {
        "email": email_clean,
        "purpose": purpose,
        "expires_at": expires_at,
        "dev_otp": otp_code,  # For local dev preview
    }


async def verify_otp(session: AsyncSession, email: str, otp_code: str, purpose: str = "email_verification") -> OtpVerificationResponse:
    """Validate an OTP and, on success, mark the user as verified and issue a JWT.
    Handles expiration, attempt limits, and idempotent usage.
    """
    email_clean = email.strip().lower()
    now = datetime.now(timezone.utc)

    # Fetch the most recent unused OTP for this email/purpose
    stmt = (
        select(OTPCode)
        .where(
            OTPCode.email == email_clean,
            OTPCode.purpose == purpose,
            OTPCode.is_used == False,
        )
        .order_by(OTPCode.created_at.desc())
    )
    result = await session.exec(stmt)
    otp_record: Optional[OTPCode] = result.first()
    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active verification code found for this email. Please request a new code.",
        )

    # Expiration check
    if now > otp_record.expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This verification code has expired. Please request a new code.",
        )

    # Attempt limit (max 5 failures)
    if otp_record.attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect attempts. This code is invalidated. Please request a new code.",
        )

    # Verify code
    if otp_record.code != otp_code.strip():
        # Increment attempts
        stmt = select(OTPCode).where(OTPCode.id == otp_record.id)
        r = await session.exec(stmt)
        rec = r.one()
        rec.attempts += 1
        session.add(rec)
        await session.commit()
        remaining = 5 - rec.attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incorrect verification code. ({remaining} attempts remaining).",
        )

    # Mark OTP as used
    otp_record.is_used = True
    otp_record.verified_at = now
    session.add(otp_record)
    await session.commit()

    # Mark user as verified (if exists)
    stmt_user = select(User).where(User.email == email_clean)
    user_res = await session.exec(stmt_user)
    user: Optional[User] = user_res.first()
    access_token: Optional[str] = None
    user_response: Optional[UserResponse] = None
    if user:
        # Update verification fields
        setattr(user, "is_verified", True)
        setattr(user, "email_verified", True)
        setattr(user, "updated_at", now)
        session.add(user)
        await session.commit()
        # Issue JWT
        access_token = create_access_token(
            subject=str(user.id),
            extra_claims={"email": user.email, "role": user.role},
        )
        user_response = UserResponse.from_orm(user)
        user_response.is_verified = True  # type: ignore – schema has this field

    return OtpVerificationResponse(
        is_verified=True,
        email=email_clean,
        access_token=access_token,
        token_type="bearer",
        user=user_response,
    )
