<<<<<<< HEAD
"""Shared pytest fixtures for Phase 1 foundation tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """Return a synchronous TestClient wired to a fresh FastAPI app instance."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
=======
"""
Pytest Configuration & Fixtures
Uses an in-memory SQLite database via aiosqlite for isolated test runs.
No real MySQL server or SMTP connection is required.
"""

import os
import pytest
import pytest_asyncio
from unittest.mock import patch, MagicMock
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel

# --- MUST set env vars before any app import ---
os.environ["MYSQL_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test_super_secret_jwt_key_for_unit_tests_only_2026"

# Patch the engine before importing app modules
import app.database.sql as sql_module
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession

_test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    echo=False,
    future=True,
    connect_args={"check_same_thread": False},
)
_test_session_factory = async_sessionmaker(_test_engine, class_=AsyncSession, expire_on_commit=False)

# Inject test engine so lifespan and all sessions use SQLite
sql_module.override_engine(_test_engine)

# Patch send_otp_email at import level so no SMTP call ever fires during tests
import app.services.email_service as _email_svc
_email_svc.send_otp_email = lambda *a, **kw: True  # no-op

from app.database.sql import get_async_session
from app.main import app


@pytest_asyncio.fixture(autouse=True, scope="function")
async def setup_test_db():
    """Create all tables before each test, drop after."""
    async with _test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield
    async with _test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)


async def _override_get_async_session():
    async with _test_session_factory() as session:
        yield session


app.dependency_overrides[get_async_session] = _override_get_async_session


@pytest_asyncio.fixture
async def async_client():
    """Asynchronous HTTP test client for FastAPI routes."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client



>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
