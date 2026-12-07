
"""
Course database model for LMS.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


class Course(SQLModel, table=True):
    __tablename__ = "courses"

    id: Optional[int] = Field(
        default=None,
        primary_key=True
    )

    title: str = Field(
        nullable=False,
        max_length=200,
        index=True
    )

    description: Optional[str] = Field(
        default=None,
        nullable=True
    )

    price: float = Field(
        default=0.0,
        nullable=False
    )

    level: str = Field(
        default="Beginner",
        nullable=False,
        max_length=50
    )

    language: str = Field(
        default="English",
        nullable=False,
        max_length=50
    )

    thumbnail_url: Optional[str] = Field(
        default=None,
        nullable=True,
        max_length=500
    )

    category_id: int = Field(
        foreign_key="categories.id",
        nullable=False,
        index=True
    )

    is_published: bool = Field(
        default=False,
        nullable=False
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False
    )
