"""Course & Lesson Management Routes + Direct Video Upload"""

import os
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.sql import get_async_session
from app.schemas.auth import StandardResponse
from app.schemas.course import CourseCreate, CourseResponse, LessonCreate, LessonResponse
from app.services.course_service import (
    add_lesson_to_course,
    create_course,
    delete_course,
    delete_lesson,
    get_course_by_id,
    list_courses,
)

router = APIRouter(prefix="/courses", tags=["Courses"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "videos"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm", ".ogg", ".mov", ".mkv"}


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[List[CourseResponse]],
    summary="List all courses with lessons",
)
async def get_courses_endpoint(db: AsyncSession = Depends(get_async_session)):
    courses = await list_courses(db)
    return StandardResponse[List[CourseResponse]](
        success=True,
        message="Courses retrieved successfully.",
        data=courses,
    )


@router.get(
    "/videos/{filename}",
    summary="Stream an uploaded course video file",
)
async def serve_uploaded_video(filename: str):
    safe_name = os.path.basename(filename)
    file_path = UPLOAD_DIR / safe_name
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video file not found.")
    return FileResponse(path=str(file_path))


@router.get(
    "/{course_id}",
    status_code=status.HTTP_200_OK,
    response_model=StandardResponse[CourseResponse],
    summary="Get a single course with lessons",
)
async def get_course_endpoint(course_id: int, db: AsyncSession = Depends(get_async_session)):
    course = await get_course_by_id(db, course_id)
    return StandardResponse[CourseResponse](
        success=True,
        message="Course retrieved successfully.",
        data=course,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[CourseResponse],
    summary="Create a new course with optional lessons",
)
async def create_course_endpoint(
    payload: CourseCreate,
    db: AsyncSession = Depends(get_async_session),
):
    course = await create_course(db, payload)
    return StandardResponse[CourseResponse](
        success=True,
        message="Course created successfully.",
        data=course,
    )


@router.post(
    "/{course_id}/lessons",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[LessonResponse],
    summary="Add a lesson to an existing course",
)
async def add_lesson_endpoint(
    course_id: int,
    payload: LessonCreate,
    db: AsyncSession = Depends(get_async_session),
):
    lesson = await add_lesson_to_course(db, course_id, payload)
    return StandardResponse[LessonResponse](
        success=True,
        message="Lesson added successfully.",
        data=lesson,
    )


@router.post(
    "/upload-video",
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video file directly for a course lesson",
)
async def upload_video_endpoint(file: UploadFile = File(...)):
    ext = Path(file.filename or "video.mp4").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}.",
        )

    unique_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = UPLOAD_DIR / unique_name

    content = await file.read()
    with open(dest_path, "wb") as out_file:
        out_file.write(content)

    return {
        "success": True,
        "message": "Video uploaded successfully.",
        "data": {
            "filename": unique_name,
            "original_name": file.filename,
            "video_url": f"/api/v1/courses/videos/{unique_name}",
        },
    }


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a course and its lessons",
)
async def delete_course_endpoint(course_id: int, db: AsyncSession = Depends(get_async_session)):
    await delete_course(db, course_id)
    return {"success": True, "message": "Course deleted successfully.", "data": None}


@router.delete(
    "/lessons/{lesson_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a single lesson",
)
async def delete_lesson_endpoint(lesson_id: int, db: AsyncSession = Depends(get_async_session)):
    await delete_lesson(db, lesson_id)
    return {"success": True, "message": "Lesson deleted successfully.", "data": None}
