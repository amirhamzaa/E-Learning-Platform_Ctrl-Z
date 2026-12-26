
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.sql import get_async_session
from app.models.course import Course
from app.models.category import Category
from app.schemas.course import (
    CourseCreate,
    CourseUpdate,
    CourseResponse,
)

router = APIRouter(prefix="/courses", tags=["Courses"])


# 1. Create a new course
@router.post(
    "/",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_course(
    payload: CourseCreate,
    db: AsyncSession = Depends(get_async_session),
):
    # Validate course title
    title = payload.title.strip()

    if not title:
        raise HTTPException(
            status_code=400,
            detail="Course title cannot be empty",
        )

    # Validate course price
    if payload.price < 0:
        raise HTTPException(
            status_code=400,
            detail="Course price cannot be negative",
        )

    # Check whether category exists
    category = await db.get(Category, payload.category_id)

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found",
        )

    course = Course(
        title=title,
        description=payload.description,
        price=payload.price,
        level=payload.level,
        language=payload.language,
        thumbnail_url=payload.thumbnail_url,
        category_id=payload.category_id,
    )

    db.add(course)
    await db.commit()
    await db.refresh(course)

    return course


# 2. Get all courses
@router.get("/", response_model=list[CourseResponse])
async def get_courses(
    db: AsyncSession = Depends(get_async_session),
):
    result = await db.exec(
        select(Course).order_by(Course.id)
    )

    return result.all()


# 3. Get one course by ID
@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    course = await db.get(Course, course_id)

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    return course


# 4. Update a course
@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: int,
    payload: CourseUpdate,
    db: AsyncSession = Depends(get_async_session),
):
    course = await db.get(Course, course_id)

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    update_data = payload.model_dump(exclude_unset=True)

    # Validate title if provided
    if "title" in update_data:
        title = update_data["title"]

        if title is None or not title.strip():
            raise HTTPException(
                status_code=400,
                detail="Course title cannot be empty",
            )

        update_data["title"] = title.strip()

    # Validate price if provided
    if "price" in update_data:
        price = update_data["price"]

        if price is None or price < 0:
            raise HTTPException(
                status_code=400,
                detail="Course price cannot be negative or null",
            )

    # Validate category if provided
    if "category_id" in update_data:
        category_id = update_data["category_id"]

        if category_id is None:
            raise HTTPException(
                status_code=400,
                detail="Category ID cannot be null",
            )

        category = await db.get(Category, category_id)

        if not category:
            raise HTTPException(
                status_code=404,
                detail="Category not found",
            )

    # Apply updates
    for key, value in update_data.items():
        setattr(course, key, value)

    course.updated_at = datetime.now(timezone.utc)

    db.add(course)
    await db.commit()
    await db.refresh(course)

    return course


# 5. Delete a course
@router.delete("/{course_id}")
async def delete_course(
    course_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    course = await db.get(Course, course_id)

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    await db.delete(course)
    await db.commit()

    return {
        "success": True,
        "message": "Course deleted successfully",
    }
