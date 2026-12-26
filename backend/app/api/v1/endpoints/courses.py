"""Public student-facing course catalog endpoints.

Enforces:
- Only published and approved courses are accessible
- Unapproved and draft curriculum items are strictly excluded
- Preview lessons only reveal video_url; non-preview lessons omit video_url
"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.course import CategoryResponse, PublicCourseDetailResponse, PublicCourseListItem
from app.services.course import (
    get_public_course_detail,
    get_public_courses_catalog,
    list_categories,
)

router = APIRouter(prefix="/courses", tags=["Public Courses"])


@router.get(
    "/categories",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List active categories for course catalog filtering",
)
def get_catalog_categories(
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """Retrieve all active course categories."""
    cats = list_categories(db, is_active_only=True)
    return [CategoryResponse.model_validate(c) for c in cats]


@router.get(
    "",
    response_model=PaginatedResponse[PublicCourseListItem],
    status_code=status.HTTP_200_OK,
    summary="List published courses in the public catalog",
)
def list_public_courses(
    category: str | None = Query(None, description="Category slug or name filter"),
    level: str | None = Query(None, description="Course difficulty level: beginner, intermediate, advanced, all_levels"),
    search: str | None = Query(None, description="Search keyword for course title and description"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PublicCourseListItem]:
    """Retrieve published courses with pagination and keyword filtering."""
    items_data, total = get_public_courses_catalog(
        db,
        category_slug=category,
        level=level,
        search=search,
        page=page,
        page_size=page_size,
    )

    items = [PublicCourseListItem.model_validate(item) for item in items_data]
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        success=True,
        items=items,
        meta=PaginatedMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        ),
    )


@router.get(
    "/{slug}",
    response_model=PublicCourseDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full public details of a published course by slug",
)
def get_public_course(
    slug: str,
    db: Session = Depends(get_db),
) -> PublicCourseDetailResponse:
    """Retrieve complete curriculum and instructor profile for a published course.
    
    If course is not published, returns 404 Not Found.
    """
    detail = get_public_course_detail(db, slug=slug)
    return PublicCourseDetailResponse.model_validate(detail)
