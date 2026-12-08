"""Course & Lesson Pydantic Schemas"""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


VideoSourceType = Literal["youtube", "gdrive", "upload"]


class LessonCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    module_title: str = Field(default="Module 1: Core Lessons", max_length=255)
    order_index: int = Field(default=1, ge=1)
    duration_label: str = Field(default="15:00", max_length=40)
    video_type: VideoSourceType = Field(default="youtube")
    video_url: str = Field(..., min_length=3, max_length=1000)
    description: str = Field(default="", max_length=2000)


class LessonResponse(BaseModel):
    id: int
    course_id: int
    title: str
    module_title: str
    order_index: int
    duration_label: str
    video_type: str
    video_url: str
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CourseCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(default="", max_length=5000)
    category: str = Field(default="Web & Software Dev", max_length=120)
    instructor_name: str = Field(default="Engr. Tanvir Hasan", max_length=120)
    level: str = Field(default="Intermediate", max_length=60)
    price: float = Field(default=0.0, ge=0.0)
    is_free: bool = Field(default=False)
    thumbnail_url: str = Field(default="/images/video-learn-screen.jpg", max_length=500)
    is_published: bool = Field(default=True)
    lessons: List[LessonCreate] = Field(default_factory=list)


class CourseResponse(BaseModel):
    id: int
    title: str
    slug: str
    description: str
    category: str
    instructor_name: str
    level: str
    price: float
    is_free: bool
    thumbnail_url: str
    is_published: bool
    created_at: datetime
    lessons: List[LessonResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
