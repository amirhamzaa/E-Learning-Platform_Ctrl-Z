
from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel


# Data required to create a course
class CourseCreate(SQLModel):
    title: str
    description: Optional[str] = None
    price: float = 0.0
    level: str = "Beginner"
    language: str = "English"
    thumbnail_url: Optional[str] = None
    category_id: int


# Data allowed when updating a course
class CourseUpdate(SQLModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    level: Optional[str] = None
    language: Optional[str] = None
    thumbnail_url: Optional[str] = None
    category_id: Optional[int] = None
    is_published: Optional[bool] = None


# Data returned by the API
class CourseResponse(SQLModel):
    id: int
    title: str
    description: Optional[str]
    price: float
    level: str
    language: str
    thumbnail_url: Optional[str]
    category_id: int
    is_published: bool
    created_at: datetime
    updated_at: datetime
