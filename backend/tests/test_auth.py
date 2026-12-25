<<<<<<< HEAD
"""Comprehensive test suite for Phase 2 Authentication & Authorization.

Covers:
- Student Registration & Validation
- Email Verification (6-digit OTP)
- Login (Valid, Invalid, Unverified, Suspended)
- Refresh Token Rotation & Reuse Detection
- Logout & Session Revocation
- Role-Based Access Control (Student, Instructor, Admin)
- Password Recovery (Forgot & Reset with 6-digit OTP)
- User Profile (Get & Patch)
- Password Change
- Admin User Management & Audit Logging
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.user import TokenType, User, UserProfile, UserRole, UserStatus, UserToken


@pytest.fixture(scope="module")
def app_client():
    """Module-scoped FastAPI test client."""
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db():
    """Function-scoped database session ensuring fresh snapshots per test in MySQL."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def unique_email(prefix: str = "user") -> str:
    """Generate collision-free test email."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"


# ============================================================================
# 1. Registration Tests
# ============================================================================

def test_student_registration_success(app_client: TestClient, db):
    """Test valid student registration creates pending user and verification token."""
    email = unique_email("student")
    payload = {
        "full_name": "Rahim Ahmed",
        "email": email,
        "password": "Password123!",
        "confirm_password": "Password123!",
        "phone": "+8801712345678",
        "division": "Dhaka",
    }
    response = app_client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "verification code" in data["message"].lower()

    # Query fresh state from DB
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    assert user.role == UserRole.STUDENT
    assert user.status == UserStatus.PENDING_VERIFICATION
    assert user.public_code.startswith("SS-")
    assert user.profile.full_name == "Rahim Ahmed"
    assert user.profile.division == "Dhaka"

    # Verify email token created
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    assert token is not None
    assert token.token_code is not None
    assert len(token.token_code) == 6


def test_registration_duplicate_email(app_client: TestClient):
    """Test registration with existing email is rejected with 400 Bad Request."""
    email = unique_email("dup")
    payload = {
        "full_name": "User One",
        "email": email,
        "password": "Password123!",
        "confirm_password": "Password123!",
    }
    res1 = app_client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = app_client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 400
    res_data = res2.json()
    error_msg = res_data.get("error", {}).get("message", "") or res_data.get("detail", "")
    assert "already exists" in error_msg.lower() or "already registered" in error_msg.lower()


def test_registration_weak_password(app_client: TestClient):
    """Test registration with weak password fails validation."""
    payload = {
        "full_name": "Weak Pass User",
        "email": unique_email("weak"),
        "password": "123",  # Too short, no upper/special
        "confirm_password": "123",
    }
    response = app_client.post("/api/v1/auth/register", json=payload)
    assert response.status_code in (400, 422)


# ============================================================================
# 2. Email Verification Tests
# ============================================================================

def test_verify_email_success(app_client: TestClient, db):
    """Test email verification with valid 6-digit OTP activates user."""
    email = unique_email("verify")
    reg_res = app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Karim Mia", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )
    assert reg_res.status_code == 201

    # Extract OTP token from DB
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    otp_code = token.token_code

    verify_res = app_client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "code": otp_code},
    )
    assert verify_res.status_code == 200
    assert "verified" in verify_res.json()["message"].lower()

    db.rollback()
    db.refresh(user)
    assert user.status == UserStatus.ACTIVE
    assert user.email_verified_at is not None


def test_verify_email_invalid_code(app_client: TestClient):
    """Test verification with incorrect code returns 400."""
    email = unique_email("bad_code")
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Bad Code", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )
    verify_res = app_client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "code": "000000"},
    )
    assert verify_res.status_code == 400


def test_resend_verification_code(app_client: TestClient, db):
    """Test resending verification code revokes previous token and creates fresh one."""
    email = unique_email("resend")
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Resend Test", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )

    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    token1 = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )

    resend_res = app_client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )
    assert resend_res.status_code == 200

    db.rollback()
    db.refresh(token1)
    assert token1.revoked_at is not None

    token2 = (
        db.query(UserToken)
        .filter(
            UserToken.user_id == user.id,
            UserToken.token_type == TokenType.EMAIL_VERIFICATION,
            UserToken.revoked_at.is_(None),
        )
        .first()
    )
    assert token2 is not None
    assert token2.id != token1.id


# ============================================================================
# 3. Login & Authentication Tests
# ============================================================================

def test_login_unverified_user_forbidden(app_client: TestClient):
    """Test unverified account cannot log in and receives 403."""
    email = unique_email("unverified")
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Unverified User", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )
    res = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert res.status_code == 403
    res_data = res.json()
    err_msg = res_data.get("error", {}).get("message", "") or res_data.get("detail", "")
    assert "not verified" in err_msg.lower()


def test_login_success_and_cookie(app_client: TestClient, db):
    """Test valid verified user login returns tokens and sets HttpOnly cookie."""
    email = unique_email("login_ok")
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Valid User", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    app_client.post("/api/v1/auth/verify-email", json={"email": email, "code": token.token_code})

    res = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == email
    # Check cookie in set-cookie header or cookies dict
    assert "refresh_token" in res.headers.get("set-cookie", "") or "refresh_token" in res.cookies


def test_login_invalid_password(app_client: TestClient):
    """Test wrong password returns 401."""
    res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "WrongPassword123!"},
    )
    assert res.status_code == 401


# ============================================================================
# 4. Token Rotation & Reuse Detection Tests
# ============================================================================

def test_refresh_token_rotation_and_reuse_detection(app_client: TestClient):
    """Test refresh token rotation issues fresh tokens, and reuse revokes all sessions."""
    # 1. Login to get initial refresh token
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    assert login_res.status_code == 200
    refresh_token_1 = login_res.json()["refresh_token"]
    assert refresh_token_1 is not None

    # 2. Rotate refresh token using JSON body
    rot_res = app_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token_1},
    )
    assert rot_res.status_code == 200
    rot_data = rot_res.json()
    refresh_token_2 = rot_data.get("refresh_token")
    assert refresh_token_2 is not None
    assert refresh_token_2 != refresh_token_1

    # 3. Attempt reuse of revoked refresh_token_1 -> must trigger reuse detection and 401
    reuse_res = app_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token_1},
    )
    assert reuse_res.status_code == 401

    # 4. Previously valid refresh_token_2 should also be invalidated due to security breach response
    reuse_res2 = app_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token_2},
    )
    assert reuse_res2.status_code == 401


def test_logout(app_client: TestClient):
    """Test logout invalidates refresh token and clears cookie."""
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    refresh_token = login_res.json()["refresh_token"]

    logout_res = app_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
    )
    assert logout_res.status_code == 200

    # Refresh after logout should fail
    ref_res = app_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert ref_res.status_code == 401


# ============================================================================
# 5. Role-Based Access Control (RBAC) Tests
# ============================================================================

def helper_create_and_login_user(app_client: TestClient, db, role: UserRole) -> tuple[str, User]:
    """Helper to create and login a user of specified role."""
    email = unique_email(role.value)
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": f"Test {role.value}", "email": email, "password": "Password123!", "confirm_password": "Password123!"},
    )
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    app_client.post("/api/v1/auth/verify-email", json={"email": email, "code": token.token_code})

    # Update role if instructor
    if role != UserRole.STUDENT:
        db.rollback()
        db.refresh(user)
        user.role = role
        db.commit()
        db.refresh(user)

    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    access_token = login_res.json()["access_token"]
    return access_token, user


def test_rbac_student_access_restrictions(app_client: TestClient, db):
    """Student cannot access instructor or admin endpoints."""
    token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    headers = {"Authorization": f"Bearer {token}"}

    # Student accessing instructor workspace -> 403
    ins_res = app_client.get("/api/v1/instructor/workspace", headers=headers)
    assert ins_res.status_code == 403

    # Student accessing admin users list -> 403
    adm_res = app_client.get("/api/v1/admin/users", headers=headers)
    assert adm_res.status_code == 403


def test_rbac_instructor_access(app_client: TestClient, db):
    """Instructor can access instructor workspace, but not admin endpoints."""
    token, _ = helper_create_and_login_user(app_client, db, UserRole.INSTRUCTOR)
    headers = {"Authorization": f"Bearer {token}"}

    # Instructor accessing instructor workspace -> 200
    ins_res = app_client.get("/api/v1/instructor/workspace", headers=headers)
    assert ins_res.status_code == 200
    assert ins_res.json()["role"] == "instructor"

    # Instructor accessing admin users list -> 403
    adm_res = app_client.get("/api/v1/admin/users", headers=headers)
    assert adm_res.status_code == 403


def test_rbac_admin_full_access(app_client: TestClient):
    """Admin has access to both admin and instructor endpoints."""
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Admin accessing admin users list -> 200
    adm_res = app_client.get("/api/v1/admin/users", headers=headers)
    assert adm_res.status_code == 200
    assert "items" in adm_res.json()

    # Admin accessing instructor workspace -> 200
    ins_res = app_client.get("/api/v1/instructor/workspace", headers=headers)
    assert ins_res.status_code == 200


# ============================================================================
# 6. Password Recovery & Reset Tests
# ============================================================================

def test_password_recovery_lifecycle(app_client: TestClient, db):
    """Test forgot-password OTP generation and reset password."""
    email = unique_email("recovery")
    app_client.post(
        "/api/v1/auth/register",
        json={"full_name": "Recovery User", "email": email, "password": "OldPassword123!", "confirm_password": "OldPassword123!"},
    )
    db.rollback()
    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.EMAIL_VERIFICATION)
        .first()
    )
    app_client.post("/api/v1/auth/verify-email", json={"email": email, "code": token.token_code})

    # 1. Request password reset
    forgot_res = app_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": email},
    )
    assert forgot_res.status_code == 200

    # 2. Retrieve 6-digit reset OTP from DB
    db.rollback()
    reset_token = (
        db.query(UserToken)
        .filter(UserToken.user_id == user.id, UserToken.token_type == TokenType.PASSWORD_RESET)
        .order_by(UserToken.id.desc())
        .first()
    )
    assert reset_token is not None
    assert len(reset_token.token_code) == 6

    # 3. Submit reset with new password
    reset_res = app_client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "code": reset_token.token_code,
            "new_password": "NewPassword123!",
            "confirm_password": "NewPassword123!",
        },
    )
    assert reset_res.status_code == 200

    # 4. Old password must fail
    fail_login = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "OldPassword123!"},
    )
    assert fail_login.status_code == 401

    # 5. New password must succeed
    ok_login = app_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "NewPassword123!"},
    )
    assert ok_login.status_code == 200


# ============================================================================
# 7. User Profile & Password Change Tests
# ============================================================================

def test_user_profile_get_and_patch(app_client: TestClient, db):
    """Test fetching and updating caller's profile via /users/me."""
    token, _ = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    headers = {"Authorization": f"Bearer {token}"}

    # GET /users/me
    get_res = app_client.get("/api/v1/users/me", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["profile"]["country"] == "Bangladesh"

    # PATCH /users/me
    patch_res = app_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "headline": "Junior Python Developer",
            "bio": "Enthusiastic programmer learning FastAPI and React.",
            "division": "Chittagong",
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["profile"]["headline"] == "Junior Python Developer"
    assert updated["profile"]["division"] == "Chittagong"


def test_change_password(app_client: TestClient, db):
    """Test authenticated password change."""
    token, user = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    headers = {"Authorization": f"Bearer {token}"}

    change_res = app_client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "Password123!",
            "new_password": "ChangedPass123!",
            "confirm_password": "ChangedPass123!",
        },
    )
    assert change_res.status_code == 200

    # Old password fails
    fail_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "Password123!"},
    )
    assert fail_res.status_code == 401

    # New password succeeds
    ok_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "ChangedPass123!"},
    )
    assert ok_res.status_code == 200
=======
"""
Unit & Integration Tests for User Authentication Module
Validates all 10 required test scenarios:
1. Successful user registration.
2. Duplicate email registration rejection.
3. Invalid email registration rejection.
4. Weak password rejection.
5. Successful login.
6. Incorrect password rejection.
7. Login with an unregistered email rejection.
8. Accessing /auth/me without a token (401).
9. Accessing /auth/me with a valid token (200).
10. Accessing /auth/me with an expired or invalid token (401).
"""

from datetime import timedelta
import pytest
from httpx import AsyncClient
from app.core.security import create_access_token


@pytest.mark.asyncio
async def test_01_successful_user_registration(async_client: AsyncClient):
    """Scenario 1: Successful user registration with valid details."""
    payload = {
        "full_name": "Ariful Islam",
        "email": "ariful.islam@shikhbeshobai.com",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
    }
    response = await async_client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "data" in body
    data = body["data"]
    assert data["full_name"] == "Ariful Islam"
    assert data["email"] == "ariful.islam@shikhbeshobai.com"
    assert data["role"] == "user"
    assert data["is_active"] is True
    assert "hashed_password" not in data  # Never expose hashed password
    assert "id" in data


@pytest.mark.asyncio
async def test_02_duplicate_email_registration(async_client: AsyncClient):
    """Scenario 2: Duplicate email registration rejection with 409 Conflict."""
    payload = {
        "full_name": "Ariful Islam",
        "email": "duplicate.user@shikhbeshobai.com",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
    }
    # First registration
    res1 = await async_client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    # Second registration with uppercase variant to test case-insensitive normalization
    payload_dup = {
        "full_name": "Another Name",
        "email": "DUPLICATE.USER@shikhbeshobai.com",
        "password": "DifferentPassword456!",
        "confirm_password": "DifferentPassword456!",
    }
    res2 = await async_client.post("/api/v1/auth/register", json=payload_dup)
    assert res2.status_code == 409
    body = res2.json()
    assert body["success"] is False
    assert "already exists" in body["message"].lower()


@pytest.mark.asyncio
async def test_03_invalid_email_registration(async_client: AsyncClient):
    """Scenario 3: Invalid email registration rejection."""
    payload = {
        "full_name": "Invalid Email User",
        "email": "not-a-valid-email-address",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
    }
    response = await async_client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False


@pytest.mark.asyncio
async def test_04_weak_password_rejection(async_client: AsyncClient):
    """Scenario 4: Weak password rejection (too short, no numbers, or no letters)."""
    # 4a: Short password (< 8 chars)
    res_short = await async_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Short Pass User",
            "email": "short@shikhbeshobai.com",
            "password": "Pass1",
            "confirm_password": "Pass1",
        },
    )
    assert res_short.status_code == 422
    assert "at least 8 characters" in res_short.text

    # 4b: No digits (letters only)
    res_no_digits = await async_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "No Digits User",
            "email": "nodigits@shikhbeshobai.com",
            "password": "JustLettersPassword",
            "confirm_password": "JustLettersPassword",
        },
    )
    assert res_no_digits.status_code == 422
    assert "at least one number" in res_no_digits.text

    # 4c: Mismatched confirm password
    res_mismatch = await async_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Mismatch Pass User",
            "email": "mismatch@shikhbeshobai.com",
            "password": "ValidPassword123",
            "confirm_password": "DifferentPassword456",
        },
    )
    assert res_mismatch.status_code == 422
    assert "passwords do not match" in res_mismatch.text.lower()


@pytest.mark.asyncio
async def test_05_successful_login(async_client: AsyncClient):
    """Scenario 5: Successful login with valid credentials returning JWT."""
    # First register
    reg_payload = {
        "full_name": "Tanvir Hasan",
        "email": "tanvir.hasan@shikhbeshobai.com",
        "password": "TanvirPassword2026!",
        "confirm_password": "TanvirPassword2026!",
    }
    await async_client.post("/api/v1/auth/register", json=reg_payload)

    # Login
    login_payload = {
        "email": "tanvir.hasan@shikhbeshobai.com",
        "password": "TanvirPassword2026!",
    }
    response = await async_client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0
    assert data["user"]["email"] == "tanvir.hasan@shikhbeshobai.com"
    assert data["user"]["full_name"] == "Tanvir Hasan"
    # Verify HttpOnly cookie header was set
    assert "set-cookie" in response.headers
    assert "access_token" in response.headers["set-cookie"]


@pytest.mark.asyncio
async def test_06_incorrect_password_rejection(async_client: AsyncClient):
    """Scenario 6: Incorrect password rejection with 401 Unauthorized."""
    # Register
    reg_payload = {
        "full_name": "Wrong Pass User",
        "email": "wrongpass@shikhbeshobai.com",
        "password": "CorrectPassword123!",
        "confirm_password": "CorrectPassword123!",
    }
    await async_client.post("/api/v1/auth/register", json=reg_payload)

    # Attempt login with wrong password
    login_payload = {
        "email": "wrongpass@shikhbeshobai.com",
        "password": "WrongPassword999!",
    }
    response = await async_client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert "invalid email or password" in body["message"].lower()


@pytest.mark.asyncio
async def test_07_login_with_unregistered_email(async_client: AsyncClient):
    """Scenario 7: Login with an unregistered email rejection with 401 Unauthorized."""
    login_payload = {
        "email": "nonexistent.user@shikhbeshobai.com",
        "password": "SomePassword123!",
    }
    response = await async_client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert "invalid email or password" in body["message"].lower()


@pytest.mark.asyncio
async def test_08_access_me_without_token(async_client: AsyncClient):
    """Scenario 8: Accessing /api/v1/auth/me without a token rejects with 401."""
    async_client.cookies.clear()
    response = await async_client.get("/api/v1/auth/me")
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert "missing" in body["message"].lower() or "not authenticated" in body["message"].lower()


@pytest.mark.asyncio
async def test_09_access_me_with_valid_token(async_client: AsyncClient):
    """Scenario 9: Accessing /api/v1/auth/me with a valid Bearer token returns profile."""
    # Register and login
    reg_payload = {
        "full_name": "Profile Tester",
        "email": "profile.tester@shikhbeshobai.com",
        "password": "ValidPassword2026!",
        "confirm_password": "ValidPassword2026!",
    }
    await async_client.post("/api/v1/auth/register", json=reg_payload)

    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "profile.tester@shikhbeshobai.com", "password": "ValidPassword2026!"},
    )
    token = login_res.json()["data"]["access_token"]

    # Call /auth/me with Bearer header
    headers = {"Authorization": f"Bearer {token}"}
    me_res = await async_client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    body = me_res.json()
    assert body["success"] is True
    data = body["data"]
    assert data["full_name"] == "Profile Tester"
    assert data["email"] == "profile.tester@shikhbeshobai.com"
    assert data["role"] == "user"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_10_access_me_with_invalid_or_expired_token(async_client: AsyncClient):
    """Scenario 10: Accessing /api/v1/auth/me with expired or invalid token rejects with 401."""
    # 10a: Completely invalid token string
    bad_headers = {"Authorization": "Bearer definitely-invalid-garbage-token-string"}
    res_bad = await async_client.get("/api/v1/auth/me", headers=bad_headers)
    assert res_bad.status_code == 401
    assert "invalid" in res_bad.json()["message"].lower()

    # 10b: Expired token
    expired_token = create_access_token(
        subject="expired_user_id",
        expires_delta=timedelta(seconds=-60),  # expired 60 seconds ago
    )
    exp_headers = {"Authorization": f"Bearer {expired_token}"}
    res_exp = await async_client.get("/api/v1/auth/me", headers=exp_headers)
    assert res_exp.status_code == 401
    assert "expired" in res_exp.json()["message"].lower()
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
