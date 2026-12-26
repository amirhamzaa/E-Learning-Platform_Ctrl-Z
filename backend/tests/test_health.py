"""Phase 1 tests covering health endpoints, config validation, CORS, and error handling."""

from pydantic import ValidationError
import pytest

from app.api.v1.endpoints import health as health_endpoint
from app.core.config import Settings


def test_health_endpoint_returns_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "Shikhbe Shobai LMS API"
    assert body["version"] == "0.1.0"
    assert "timestamp" in body


def test_security_headers_are_attached(client):
    response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert (
        response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    )


def test_cors_allows_configured_frontend_origin(client):
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:3000"
    )


def test_database_health_connected(client, monkeypatch):
    monkeypatch.setattr(health_endpoint, "check_db_connection", lambda: True)
    response = client.get("/api/v1/health/db")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "connected",
        "dialect": "mysql",
        "detail": None,
    }


def test_database_health_disconnected_returns_503_without_leaking_secrets(
    client, monkeypatch
):
    monkeypatch.setattr(health_endpoint, "check_db_connection", lambda: False)
    response = client.get("/api/v1/health/db")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "disconnected"
    assert body["dialect"] == "mysql"
    assert "mysql+pymysql://" not in str(body)


def test_not_found_returns_standardized_error_envelope(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "HTTP_404"
    assert "message" in body["error"]


def test_openapi_schema_includes_health_routes(client):
    response = client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/health/db" in paths


def test_settings_enforce_mysql_only_database_url():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, DATABASE_URL="sqlite:///./local.db")

    with pytest.raises(ValidationError):
        Settings(_env_file=None, DATABASE_URL="mongodb://localhost:27017/lms")


def test_settings_build_mysql_pymysql_uri_with_utf8mb4():
    cfg = Settings(
        _env_file=None,
        MYSQL_HOST="127.0.0.1",
        MYSQL_PORT=3306,
        MYSQL_USER="lms_user",
        MYSQL_PASSWORD="p@ss/word",
        MYSQL_DATABASE="shikhbe_shobai_lms",
        MYSQL_CHARSET="utf8mb4",
    )
    assert cfg.sqlalchemy_database_uri == (
        "mysql+pymysql://lms_user:p%40ss%2Fword@127.0.0.1:3306/"
        "shikhbe_shobai_lms?charset=utf8mb4"
    )
