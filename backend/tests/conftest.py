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
