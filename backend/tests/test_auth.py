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
