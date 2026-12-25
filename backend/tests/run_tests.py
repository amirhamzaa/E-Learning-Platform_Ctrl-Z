"""
Direct Async Test Runner for Authentication Module
Executes all 10 scenarios cleanly with httpx AsyncClient and reports results
"""

import asyncio
import os
import sys

# Ensure backend directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Set testing environment variables
os.environ["USE_MOCK_DB"] = "true"
os.environ["JWT_SECRET_KEY"] = "test_super_secret_jwt_key_for_unit_tests_only_2026"
os.environ["DATABASE_NAME"] = "test_shikhbe_shobai_lms"

from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient
from app.core.config import settings
from app.core.security import create_access_token
from app.database import mongodb
from app.main import app
from datetime import timedelta


async def run_all_tests():
    print("=" * 60)
    print("RUNNING 10 AUTHENTICATION TEST SCENARIOS")
    print("=" * 60)

    # Initialize in-memory mock database
    mongodb.db_manager.client = AsyncMongoMockClient()
    mongodb.db_manager.db = mongodb.db_manager.client[settings.DATABASE_NAME]
    mongodb.db_manager.is_mock = True

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Scenario 1: Successful Registration
        print("\n[Scenario 1] Successful user registration...")
        reg_payload = {
            "full_name": "Ariful Islam",
            "email": "ariful.islam@shikhbeshobai.com",
            "password": "SecurePassword123!",
            "confirm_password": "SecurePassword123!",
        }
        r1 = await client.post("/api/v1/auth/register", json=reg_payload)
        assert r1.status_code == 201, f"Expected 201, got {r1.status_code}: {r1.text}"
        data1 = r1.json()["data"]
        assert data1["email"] == "ariful.islam@shikhbeshobai.com"
        assert data1["role"] == "user"
        assert "hashed_password" not in data1
        print("  ✓ Passed: User registered with ID", data1["id"])

        # Scenario 2: Duplicate Email Rejection
        print("\n[Scenario 2] Duplicate email registration rejection...")
        dup_payload = {
            "full_name": "Ariful Duplicate",
            "email": "ARIFUL.ISLAM@shikhbeshobai.com",  # uppercase variant to test normalization
            "password": "SecurePassword123!",
            "confirm_password": "SecurePassword123!",
        }
        r2 = await client.post("/api/v1/auth/register", json=dup_payload)
        assert r2.status_code == 409, f"Expected 409, got {r2.status_code}: {r2.text}"
        assert "already exists" in r2.json()["message"].lower()
        print("  ✓ Passed: Duplicate normalized email rejected with 409 Conflict")

        # Scenario 3: Invalid Email Rejection
        print("\n[Scenario 3] Invalid email format rejection...")
        r3 = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Invalid Email",
                "email": "not-an-email",
                "password": "SecurePassword123!",
                "confirm_password": "SecurePassword123!",
            },
        )
        assert r3.status_code == 422, f"Expected 422, got {r3.status_code}"
        print("  ✓ Passed: Malformed email rejected with 422")

        # Scenario 4: Weak Password Rejection
        print("\n[Scenario 4] Weak password rejection...")
        # 4a: Short
        r4a = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Short",
                "email": "short@shikhbeshobai.com",
                "password": "Pass1",
                "confirm_password": "Pass1",
            },
        )
        assert r4a.status_code == 422
        # 4b: No numbers
        r4b = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "NoNum",
                "email": "nonum@shikhbeshobai.com",
                "password": "LettersOnlyPassword",
                "confirm_password": "LettersOnlyPassword",
            },
        )
        assert r4b.status_code == 422
        # 4c: Mismatch
        r4c = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Mismatch",
                "email": "mismatch@shikhbeshobai.com",
                "password": "ValidPassword123!",
                "confirm_password": "DifferentPassword456!",
            },
        )
        assert r4c.status_code == 422
        print("  ✓ Passed: Short, letters-only, and mismatched passwords rejected with 422")

        # Scenario 5: Successful Login
        print("\n[Scenario 5] Successful user login...")
        login_payload = {
            "email": "ariful.islam@shikhbeshobai.com",
            "password": "SecurePassword123!",
        }
        r5 = await client.post("/api/v1/auth/login", json=login_payload)
        assert r5.status_code == 200, f"Expected 200, got {r5.status_code}: {r5.text}"
        token_data = r5.json()["data"]
        access_token = token_data["access_token"]
        assert token_data["token_type"] == "bearer"
        assert token_data["user"]["email"] == "ariful.islam@shikhbeshobai.com"
        assert "set-cookie" in r5.headers
        print("  ✓ Passed: JWT issued, user info returned, and cookie set")

        # Scenario 6: Incorrect Password Rejection
        print("\n[Scenario 6] Incorrect password rejection...")
        r6 = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "ariful.islam@shikhbeshobai.com",
                "password": "WrongPassword999!",
            },
        )
        assert r6.status_code == 401, f"Expected 401, got {r6.status_code}"
        assert "invalid email or password" in r6.json()["message"].lower()
        print("  ✓ Passed: Incorrect password rejected with 401 Unauthorized")

        # Scenario 7: Unregistered Email Login Rejection
        print("\n[Scenario 7] Unregistered email login rejection...")
        r7 = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "unknown.user@shikhbeshobai.com",
                "password": "Password123!",
            },
        )
        assert r7.status_code == 401, f"Expected 401, got {r7.status_code}"
        assert "invalid email or password" in r7.json()["message"].lower()
        print("  ✓ Passed: Unregistered email rejected with 401 Unauthorized")

        # Scenario 8: Access /auth/me Without Token
        print("\n[Scenario 8] Access /auth/me without token...")
        client.cookies.clear()  # clear cookie set from login scenario 5
        r8 = await client.get("/api/v1/auth/me")
        assert r8.status_code == 401, f"Expected 401, got {r8.status_code}"
        print("  ✓ Passed: Unauthenticated request rejected with 401")

        # Scenario 9: Access /auth/me With Valid Token
        print("\n[Scenario 9] Access /auth/me with valid Bearer token...")
        headers = {"Authorization": f"Bearer {access_token}"}
        r9 = await client.get("/api/v1/auth/me", headers=headers)
        assert r9.status_code == 200, f"Expected 200, got {r9.status_code}: {r9.text}"
        user_profile = r9.json()["data"]
        assert user_profile["email"] == "ariful.islam@shikhbeshobai.com"
        assert user_profile["full_name"] == "Ariful Islam"
        print("  ✓ Passed: Current user profile retrieved successfully")

        # Scenario 10: Access /auth/me With Invalid or Expired Token
        print("\n[Scenario 10] Access /auth/me with invalid/expired token...")
        # 10a: Garbled token
        r10a = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer bad-token-data"},
        )
        assert r10a.status_code == 401
        # 10b: Expired token
        expired_jwt = create_access_token(
            subject=user_profile["id"],
            expires_delta=timedelta(seconds=-30),
        )
        r10b = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_jwt}"},
        )
        assert r10b.status_code == 401
        assert "expired" in r10b.json()["message"].lower()
        print("  ✓ Passed: Invalid and expired tokens rejected with 401")

        # Scenario 11: Request OTP for a new recipient
        print("\n[Scenario 11] Request OTP code via /api/v1/auth/send-otp...")
        test_email = "new.student@shikhbeshobai.com"
        r11 = await client.post(
            "/api/v1/auth/send-otp",
            json={"email": test_email, "purpose": "email_verification"},
        )
        assert r11.status_code == 200, f"Expected 200, got {r11.status_code}"
        otp_data = r11.json()["data"]
        assert "expires_at" in otp_data
        dev_otp = otp_data.get("dev_otp")
        print("  ✓ Passed: OTP generated and dispatched to email (code:", dev_otp, ")")

        # Scenario 12: Verify Invalid OTP Code Rejection
        print("\n[Scenario 12] Invalid OTP code rejected with 400...")
        r12 = await client.post(
            "/api/v1/auth/verify-otp",
            json={
                "email": test_email,
                "otp_code": "000000",
                "purpose": "email_verification",
            },
        )
        assert r12.status_code == 400, f"Expected 400, got {r12.status_code}"
        assert "incorrect" in r12.json()["message"].lower()
        print("  ✓ Passed: Invalid OTP rejected with 400 Bad Request")

        # Scenario 13: Verify Valid OTP Code Success
        print("\n[Scenario 13] Verify valid OTP code success...")
        r13 = await client.post(
            "/api/v1/auth/verify-otp",
            json={
                "email": test_email,
                "otp_code": dev_otp,
                "purpose": "email_verification",
            },
        )
        assert r13.status_code == 200, f"Expected 200, got {r13.status_code}: {r13.text}"
        ver_data = r13.json()["data"]
        assert ver_data["is_verified"] is True
        print("  ✓ Passed: Valid OTP verified and user marked as is_verified=True")

        # Scenario 14: Cooldown Enforcement on Rapid Resend
        print("\n[Scenario 14] Rapid resend cooldown enforcement...")
        r14 = await client.post(
            "/api/v1/auth/resend-otp",
            json={"email": test_email, "purpose": "email_verification"},
        )
        assert r14.status_code == 429, f"Expected 429, got {r14.status_code}"
        assert "please wait" in r14.json()["message"].lower()
        print("  ✓ Passed: Rapid resend rejected with 429 Too Many Requests")

    print("\n" + "=" * 60)
    print("ALL 13 TEST SCENARIOS PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
