"""Authentication and authorization service implementation."""

from datetime import datetime, timedelta, timezone
import logging
import secrets

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_numeric_otp,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.integrations.email import send_password_reset_email, send_verification_email
from app.models.user import AuditLog, TokenType, User, UserProfile, UserRole, UserStatus, UserToken
from app.schemas.auth import RegisterRequest
from app.services.audit import log_security_event

logger = logging.getLogger(__name__)


def get_utc_now() -> datetime:
    """Return naive UTC datetime matching MySQL DateTime storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_unique_public_code(db: Session, prefix: str = "SS-") -> str:
    """Generate an unguessable human-readable student code (e.g. SS-84920)."""
    for _ in range(10):
        code = f"{prefix}{secrets.randbelow(90000) + 10000}"
        exists = db.query(User.id).filter(User.public_code == code).first()
        if not exists:
            return code
    # Fallback to 8-digit unique code
    return f"{prefix}{secrets.randbelow(90000000) + 10000000}"


def register_student(
    db: Session,
    *,
    data: RegisterRequest,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str]:
    """Register a new student account with pending verification."""
    existing_user = db.query(User).filter(User.email == data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists.",
        )

    public_code = generate_unique_public_code(db, prefix="SS-")
    password_hash = hash_password(data.password)

    user = User(
        public_code=public_code,
        email=data.email,
        password_hash=password_hash,
        role=UserRole.STUDENT,
        status=UserStatus.PENDING_VERIFICATION,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=data.full_name,
        phone=data.phone,
        division=data.division,
        country="Bangladesh",
    )
    db.add(profile)
    db.flush()

    # Generate 6-digit verification code
    otp_code = generate_numeric_otp(6)
    token_entry = UserToken(
        user_id=user.id,
        token_type=TokenType.EMAIL_VERIFICATION,
        token_hash=hash_token(otp_code),
        token_code=otp_code,
        expires_at=get_utc_now()
        + timedelta(minutes=settings.VERIFICATION_CODE_EXPIRE_MINUTES),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(token_entry)

    log_security_event(
        db,
        action="student_registered",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=UserRole.STUDENT.value,
        after_state={"email": user.email, "public_code": user.public_code},
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()
    db.refresh(user)

    # Dispatch verification email (SMTP or dev simulation)
    send_verification_email(
        to_email=user.email,
        full_name=profile.full_name,
        code=otp_code,
    )

    return user, otp_code


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    """Verify user credentials and active status."""
    normalized_email = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user or not verify_password(password, user.password_hash):
        log_security_event(
            db,
            action="login_failed",
            entity_type="user",
            entity_id=user.id if user else None,
            actor_role="anonymous",
            after_state={"attempted_email": normalized_email},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.status == UserStatus.PENDING_VERIFICATION or user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please verify your email before logging in.",
        )

    if user.status == UserStatus.SUSPENDED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended by administration. Please reach support.",
        )

    if user.status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is deactivated. Please contact support to reactivate.",
        )

    user.last_login_at = get_utc_now()
    log_security_event(
        db,
        action="login_success",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(user)
    return user


def create_user_session(
    db: Session,
    *,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, str]:
    """Issue JWT access token and save hashed refresh token in database."""
    access_token = create_access_token(
        subject=user.id,
        role=user.role.value,
        email=user.email,
        public_code=user.public_code,
    )

    raw_refresh_token = generate_secure_token()
    token_hash = hash_token(raw_refresh_token)

    refresh_token_entry = UserToken(
        user_id=user.id,
        token_type=TokenType.REFRESH,
        token_hash=token_hash,
        expires_at=get_utc_now()
        + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(refresh_token_entry)
    db.commit()

    return access_token, raw_refresh_token


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    """Rotate an existing refresh token: invalidate used token and issue new pair."""
    token_hash = hash_token(raw_refresh_token)
    token_entry = (
        db.query(UserToken)
        .filter(
            UserToken.token_hash == token_hash,
            UserToken.token_type == TokenType.REFRESH,
        )
        .first()
    )

    if not token_entry:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Reuse detection: if a token has already been used or revoked, invalidate ALL sessions
    if token_entry.revoked_at is not None or token_entry.used_at is not None:
        db.query(UserToken).filter(
            UserToken.user_id == token_entry.user_id,
            UserToken.token_type == TokenType.REFRESH,
            UserToken.revoked_at.is_(None),
        ).update({"revoked_at": func.now()})

        log_security_event(
            db,
            action="refresh_token_reuse_detected",
            entity_type="user_token",
            entity_id=token_entry.id,
            actor_user_id=token_entry.user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session security violation detected. All active sessions have been invalidated. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = get_utc_now()
    token_expires = (
        token_entry.expires_at.replace(tzinfo=None)
        if token_entry.expires_at.tzinfo
        else token_entry.expires_at
    )
    if token_expires < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == token_entry.user_id)
        .first()
    )

    if not user or user.status in (UserStatus.SUSPENDED, UserStatus.DEACTIVATED):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not eligible to refresh authentication tokens.",
        )

    # Mark current token as used
    token_entry.used_at = now

    # Issue new token pair
    new_access_token = create_access_token(
        subject=user.id,
        role=user.role.value,
        email=user.email,
        public_code=user.public_code,
    )
    new_raw_refresh = generate_secure_token()

    new_token_entry = UserToken(
        user_id=user.id,
        token_type=TokenType.REFRESH,
        token_hash=hash_token(new_raw_refresh),
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(new_token_entry)

    log_security_event(
        db,
        action="token_rotated",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()
    db.refresh(user)

    return user, new_access_token, new_raw_refresh


def revoke_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    """Revoke a single refresh token during user logout."""
    token_hash = hash_token(raw_refresh_token)
    token_entry = (
        db.query(UserToken)
        .filter(
            UserToken.token_hash == token_hash,
            UserToken.token_type == TokenType.REFRESH,
            UserToken.revoked_at.is_(None),
        )
        .first()
    )

    if not token_entry:
        return False

    token_entry.revoked_at = get_utc_now()
    log_security_event(
        db,
        action="user_logged_out",
        entity_type="user_token",
        entity_id=token_entry.id,
        actor_user_id=token_entry.user_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return True


def revoke_all_user_sessions(
    db: Session,
    *,
    user_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> int:
    """Revoke all active refresh sessions for a user (logout all devices / password reset)."""
    now = get_utc_now()
    updated_count = (
        db.query(UserToken)
        .filter(
            UserToken.user_id == user_id,
            UserToken.token_type == TokenType.REFRESH,
            UserToken.revoked_at.is_(None),
        )
        .update({"revoked_at": now})
    )

    log_security_event(
        db,
        action="all_sessions_revoked",
        entity_type="user",
        entity_id=user_id,
        actor_user_id=user_id,
        after_state={"revoked_count": updated_count},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return updated_count


def verify_email_code(
    db: Session,
    *,
    email: str,
    code: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    """Validate 6-digit email verification OTP and mark account verified."""
    normalized_email = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if user.email_verified_at is not None:
        return user

    target_hash = hash_token(code.strip())
    now = get_utc_now()

    token_entry = (
        db.query(UserToken)
        .filter(
            UserToken.user_id == user.id,
            UserToken.token_type == TokenType.EMAIL_VERIFICATION,
            UserToken.token_hash == target_hash,
            UserToken.used_at.is_(None),
            UserToken.revoked_at.is_(None),
            UserToken.expires_at >= now,
        )
        .first()
    )

    if not token_entry:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    token_entry.used_at = now
    user.email_verified_at = now
    if user.status == UserStatus.PENDING_VERIFICATION:
        user.status = UserStatus.ACTIVE

    log_security_event(
        db,
        action="email_verified",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()
    db.refresh(user)
    return user


def resend_verification_code(
    db: Session,
    *,
    email: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    """Generate and dispatch a fresh email verification code with rate-limit protection."""
    normalized_email = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user or user.email_verified_at is not None:
        # Don't reveal account status on public endpoint
        return True

    now = get_utc_now()

    # Invalidate previous unexpired verification codes
    db.query(UserToken).filter(
        UserToken.user_id == user.id,
        UserToken.token_type == TokenType.EMAIL_VERIFICATION,
        UserToken.used_at.is_(None),
    ).update({"revoked_at": now})

    otp_code = generate_numeric_otp(6)
    token_entry = UserToken(
        user_id=user.id,
        token_type=TokenType.EMAIL_VERIFICATION,
        token_hash=hash_token(otp_code),
        token_code=otp_code,
        expires_at=now + timedelta(minutes=settings.VERIFICATION_CODE_EXPIRE_MINUTES),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(token_entry)

    log_security_event(
        db,
        action="verification_code_resent",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()

    full_name = user.profile.full_name if user.profile else "Learner"
    send_verification_email(
        to_email=user.email,
        full_name=full_name,
        code=otp_code,
    )

    return True


def request_password_reset(
    db: Session,
    *,
    email: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> bool:
    """Request password reset without revealing whether the email exists."""
    normalized_email = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user or user.status in (UserStatus.SUSPENDED, UserStatus.DEACTIVATED):
        return True

    now = get_utc_now()

    # Invalidate existing unexpired reset codes
    db.query(UserToken).filter(
        UserToken.user_id == user.id,
        UserToken.token_type == TokenType.PASSWORD_RESET,
        UserToken.used_at.is_(None),
    ).update({"revoked_at": now})

    otp_code = generate_numeric_otp(6)
    token_entry = UserToken(
        user_id=user.id,
        token_type=TokenType.PASSWORD_RESET,
        token_hash=hash_token(otp_code),
        token_code=otp_code,
        expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_CODE_EXPIRE_MINUTES),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(token_entry)

    log_security_event(
        db,
        action="password_reset_requested",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()

    full_name = user.profile.full_name if user.profile else "Learner"
    send_password_reset_email(
        to_email=user.email,
        full_name=full_name,
        code=otp_code,
    )

    return True


def reset_password_with_code(
    db: Session,
    *,
    email: str,
    code: str,
    new_password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    """Reset user password using valid OTP code and revoke all active sessions."""
    normalized_email = email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset code.",
        )

    target_hash = hash_token(code.strip())
    now = get_utc_now()

    token_entry = (
        db.query(UserToken)
        .filter(
            UserToken.user_id == user.id,
            UserToken.token_type == TokenType.PASSWORD_RESET,
            UserToken.token_hash == target_hash,
            UserToken.used_at.is_(None),
            UserToken.revoked_at.is_(None),
            UserToken.expires_at >= now,
        )
        .first()
    )

    if not token_entry:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset code.",
        )

    token_entry.used_at = now
    user.password_hash = hash_password(new_password)

    # Invalidate all active sessions across all devices
    db.query(UserToken).filter(
        UserToken.user_id == user.id,
        UserToken.token_type == TokenType.REFRESH,
        UserToken.revoked_at.is_(None),
    ).update({"revoked_at": now})

    log_security_event(
        db,
        action="password_reset_success",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()
    db.refresh(user)
    return user


def change_user_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> User:
    """Change authenticated user password and invalidate old refresh sessions."""
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    user.password_hash = hash_password(new_password)
    now = get_utc_now()

    # Invalidate active sessions
    db.query(UserToken).filter(
        UserToken.user_id == user.id,
        UserToken.token_type == TokenType.REFRESH,
        UserToken.revoked_at.is_(None),
    ).update({"revoked_at": now})

    log_security_event(
        db,
        action="password_changed",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    db.commit()
    db.refresh(user)
    return user
