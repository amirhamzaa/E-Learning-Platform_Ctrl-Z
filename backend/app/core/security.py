<<<<<<< HEAD
"""Security primitives: Argon2id password hashing, JWT encoding/decoding, token hashing."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt

from app.core.config import settings

# Argon2id password hasher with production-grade parameters
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Password complexity rules
SPECIAL_CHAR_PATTERN = re.compile(r"[!@#$%^&*()_+\-=[\]{};':\"\\|,.<>/?]")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(hashed_password, plain_password)
=======
"""
Security Utility Module - Password Hashing & JWT Management
Uses Argon2id (OWASP recommended gold standard) and PyJWT
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from app.core.config import settings

# Initialize Argon2 Password Hasher
ph = PasswordHasher()


def get_password_hash(password: str) -> str:
    """Hash a password using Argon2id."""
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against its Argon2 hash securely."""
    try:
        return ph.verify(hashed_password, plain_password)
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
    except (VerifyMismatchError, Exception):
        return False


<<<<<<< HEAD
def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password strength according to approved security requirements."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one numerical digit (0-9)."
    if not SPECIAL_CHAR_PATTERN.search(password):
        return False, "Password must contain at least one special symbol (!@#$%^&*...)."
    return True, ""


def create_access_token(
    *,
    subject: str | int,
    role: str,
    email: str,
    public_code: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Generate a signed JWT access token containing subject and role claims."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    payload: dict[str, Any] = {
        "sub": str(subject),
        "code": public_code,
        "email": email,
        "role": role,
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access",
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify signature and expiration of a JWT access token."""
=======
def create_access_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Create a signed JWT access token with expiration and subject claims."""
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        to_encode.update(extra_claims)

    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a signed JWT access token. Raises jwt.PyJWTError on invalid/expired tokens."""
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
<<<<<<< HEAD
        options={"require": ["exp", "sub", "role", "type"]},
    )


def generate_secure_token() -> str:
    """Generate a cryptographically secure random token string for refresh tokens."""
    return secrets.token_urlsafe(48)


def generate_numeric_otp(length: int = 6) -> str:
    """Generate a cryptographically secure numeric OTP string for email verification/reset."""
    # Ensure length digits (e.g. 6 digits, 100000 - 999999)
    min_val = 10 ** (length - 1)
    max_val = (10**length) - 1
    return str(secrets.randbelow(max_val - min_val + 1) + min_val)


def hash_token(raw_token: str) -> str:
    """Generate SHA-256 hex digest of a token to store in the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
=======
    )
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
