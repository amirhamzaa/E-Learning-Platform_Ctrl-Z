"""Shared Pydantic response schemas for API consistency."""

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """Response payload for the basic API liveness health check."""

    status: str = Field(..., examples=["ok"])
    app: str
    version: str
    environment: str
    timestamp: datetime


class DatabaseHealthResponse(BaseModel):
    """Response payload for the MySQL connectivity readiness check."""

    status: str = Field(..., examples=["ok", "degraded"])
    database: str = Field(..., examples=["connected", "disconnected"])
    dialect: str = Field(default="mysql", examples=["mysql"])
    detail: str | None = None


class PaginatedMeta(BaseModel):
    """Pagination metadata reused across list endpoints in Phase 2+."""

    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1, le=100)
    total: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper for REST endpoints."""

    success: bool = True
    items: list[T]
    meta: PaginatedMeta


class MessageResponse(BaseModel):
    """Standard message response."""

    success: bool = True
    message: str
