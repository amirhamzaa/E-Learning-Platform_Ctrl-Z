"""Course & Lesson Business Logic Service (MySQL / SQLModel)"""

import re
from datetime import datetime, timezone
from typing import List

from fastapi import HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.sql import Course, Lesson
from app.schemas.course import CourseCreate, CourseResponse, LessonCreate, LessonResponse


def _slugify(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower().strip()).strip("-")
    return base or "course"


async def _build_course_response(session: AsyncSession, course: Course) -> CourseResponse:
    stmt = select(Lesson).where(Lesson.course_id == course.id).order_by(Lesson.order_index, Lesson.id)
    lessons_res = await session.exec(stmt)
    lessons = list(lessons_res.all())
    return CourseResponse(
        id=course.id,  # type: ignore[arg-type]
        title=course.title,
        slug=course.slug,
        description=course.description,
        category=course.category,
        instructor_name=course.instructor_name,
        level=course.level,
        price=course.price,
        is_free=course.is_free,
        thumbnail_url=course.thumbnail_url,
        is_published=course.is_published,
        created_at=course.created_at,
        lessons=[LessonResponse.model_validate(l) for l in lessons],
    )


async def list_courses(session: AsyncSession) -> List[CourseResponse]:
    stmt = select(Course).order_by(Course.created_at.desc(), Course.id.desc())
    result = await session.exec(stmt)
    courses = list(result.all())
    return [await _build_course_response(session, c) for c in courses]


async def get_course_by_id(session: AsyncSession, course_id: int) -> CourseResponse:
    stmt = select(Course).where(Course.id == course_id)
    result = await session.exec(stmt)
    course = result.first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")
    return await _build_course_response(session, course)


async def create_course(session: AsyncSession, payload: CourseCreate) -> CourseResponse:
    base_slug = _slugify(payload.title)
    slug = base_slug
    suffix = 1
    while True:
        existing = (await session.exec(select(Course).where(Course.slug == slug))).first()
        if not existing:
            break
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    now = datetime.now(timezone.utc)
    course = Course(
        title=payload.title.strip(),
        slug=slug,
        description=payload.description.strip(),
        category=payload.category.strip() or "Web & Software Dev",
        instructor_name=payload.instructor_name.strip() or "Engr. Tanvir Hasan",
        level=payload.level.strip() or "Intermediate",
        price=0.0 if payload.is_free else payload.price,
        is_free=payload.is_free,
        thumbnail_url=payload.thumbnail_url.strip() or "/images/video-learn-screen.jpg",
        is_published=payload.is_published,
        created_at=now,
    )
    session.add(course)
    await session.commit()
    await session.refresh(course)

    for idx, lesson_in in enumerate(payload.lessons, start=1):
        lesson = Lesson(
            course_id=course.id,  # type: ignore[arg-type]
            title=lesson_in.title.strip(),
            module_title=lesson_in.module_title.strip() or "Module 1: Core Lessons",
            order_index=lesson_in.order_index or idx,
            duration_label=lesson_in.duration_label.strip() or "15:00",
            video_type=lesson_in.video_type,
            video_url=lesson_in.video_url.strip(),
            description=lesson_in.description.strip(),
            created_at=now,
        )
        session.add(lesson)

    if payload.lessons:
        await session.commit()

    return await _build_course_response(session, course)


async def add_lesson_to_course(
    session: AsyncSession, course_id: int, payload: LessonCreate
) -> LessonResponse:
    course = (await session.exec(select(Course).where(Course.id == course_id))).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    existing_lessons = list(
        (await session.exec(select(Lesson).where(Lesson.course_id == course_id))).all()
    )
    next_order = payload.order_index if payload.order_index > 1 else len(existing_lessons) + 1

    lesson = Lesson(
        course_id=course_id,
        title=payload.title.strip(),
        module_title=payload.module_title.strip() or "Module 1: Core Lessons",
        order_index=next_order,
        duration_label=payload.duration_label.strip() or "15:00",
        video_type=payload.video_type,
        video_url=payload.video_url.strip(),
        description=payload.description.strip(),
        created_at=datetime.now(timezone.utc),
    )
    session.add(lesson)
    await session.commit()
    await session.refresh(lesson)
    return LessonResponse.model_validate(lesson)


async def delete_course(session: AsyncSession, course_id: int) -> None:
    course = (await session.exec(select(Course).where(Course.id == course_id))).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    lessons = list((await session.exec(select(Lesson).where(Lesson.course_id == course_id))).all())
    for lesson in lessons:
        await session.delete(lesson)
    await session.delete(course)
    await session.commit()


async def delete_lesson(session: AsyncSession, lesson_id: int) -> None:
    lesson = (await session.exec(select(Lesson).where(Lesson.id == lesson_id))).first()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")
    await session.delete(lesson)
    await session.commit()


async def seed_demo_course_if_empty(session: AsyncSession) -> None:
    """Create a demo course with demo lessons and videos if the courses table is empty."""
    existing = (await session.exec(select(Course))).first()
    if existing:
        return

    demo_payload = CourseCreate(
        title="Full Stack Web Development with Next.js & FastAPI (Demo Course)",
        description=(
            "A complete hands-on demo course featuring YouTube video lectures, "
            "direct MP4 video streaming, and structured modules added via Admin."
        ),
        category="Web & Software Dev",
        instructor_name="Engr. Tanvir Hasan",
        level="Intermediate",
        price=4500.0,
        is_free=False,
        thumbnail_url="/images/video-learn-screen.jpg",
        is_published=True,
        lessons=[
            LessonCreate(
                title="1.1 Introduction to Modern Full Stack Architecture",
                module_title="Module 1: Foundations & Setup",
                order_index=1,
                duration_label="14:20",
                video_type="youtube",
                video_url="https://www.youtube.com/watch?v=SqcY0GlETPk",
                description="Overview of React, Next.js App Router, and FastAPI backend communication.",
            ),
            LessonCreate(
                title="1.2 Building Interactive UI Components with Next.js",
                module_title="Module 1: Foundations & Setup",
                order_index=2,
                duration_label="18:45",
                video_type="youtube",
                video_url="https://www.youtube.com/watch?v=wm5gMKuwSYk",
                description="Creating reusable layouts, client/server components, and Tailwind styling.",
            ),
            LessonCreate(
                title="2.1 FastAPI REST APIs & MySQL Database Design",
                module_title="Module 2: Backend & Database",
                order_index=3,
                duration_label="21:10",
                video_type="youtube",
                video_url="https://www.youtube.com/watch?v=0sOvCWFmrtA",
                description="Designing SQLModel tables, async sessions, and JWT authentication.",
            ),
            LessonCreate(
                title="2.2 Direct Video Lecture Stream (MP4 Demo)",
                module_title="Module 2: Backend & Database",
                order_index=4,
                duration_label="09:56",
                video_type="upload",
                video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
                description="Demonstration of direct MP4 video playback inside the student learning player.",
            ),
        ],
    )
    await create_course(session, demo_payload)
