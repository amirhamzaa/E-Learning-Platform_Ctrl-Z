"""Health and database readiness endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.db.session import check_db_connection
from app.schemas.common import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="API liveness check",
)
def health_check() -> HealthResponse:
    """Confirm that the FastAPI service is running and responding."""
    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    responses={
        status.HTTP_200_OK: {"description": "MySQL database is reachable"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "MySQL database is unreachable"
        },
    },
    summary="MySQL database readiness check",
)
def database_health_check(response: Response) -> DatabaseHealthResponse:
    """Verify MySQL connectivity without exposing connection details."""
    if check_db_connection():
        return DatabaseHealthResponse(
            status="ok",
            database="connected",
            dialect="mysql",
        )

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DatabaseHealthResponse(
        status="degraded",
        database="disconnected",
        dialect="mysql",
        detail="Unable to reach configured MySQL database.",
    )
