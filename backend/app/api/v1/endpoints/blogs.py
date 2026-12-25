"""API Endpoints for Blog/CMS (Phase 9)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    get_db,
    require_admin,
    require_instructor,
)
from app.models.blog_and_notification import BlogPostStatus
from app.models.user import User, UserRole
from app.schemas.blog_and_notification import (
    BlogCategoryCreate,
    BlogCategoryResponse,
    BlogCategoryUpdate,
    BlogClapResponse,
    BlogPostCreate,
    BlogPostDetailResponse,
    BlogPostListResponse,
    BlogPostResponse,
    BlogPostUpdate,
)
from app.services.blog_and_notification import BlogService

router = APIRouter(prefix="/blogs", tags=["Blog & CMS"])


# ============================================================================
# Public Endpoints
# ============================================================================

@router.get("", response_model=BlogPostListResponse, summary="List published blog posts")
def list_blog_posts(
    category: str | None = Query(None, description="Category slug"),
    tag: str | None = Query(None, description="Tag keyword"),
    search: str | None = Query(None, description="Search keyword in title or content"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Retrieve published articles with category and tag filtering."""
    return BlogService.list_posts(
        db=db,
        category_slug=category,
        tag=tag,
        search=search,
        status_filter=BlogPostStatus.PUBLISHED,
        page=page,
        limit=limit,
    )


@router.get("/categories", response_model=list[BlogCategoryResponse], summary="List active blog categories")
def list_blog_categories(db: Session = Depends(get_db)):
    """Retrieve all active blog categories."""
    return BlogService.list_categories(db=db, active_only=True)


@router.get("/{slug}", response_model=BlogPostDetailResponse, summary="Get blog article by slug")
def get_blog_post_by_slug(slug: str, db: Session = Depends(get_db)):
    """Retrieve article content, author profile, and related posts."""
    return BlogService.get_post_by_slug(db=db, slug=slug, public_only=True)


@router.post("/{slug}/clap", response_model=BlogClapResponse, summary="Clap / applaud a blog post")
def clap_blog_post(slug: str, db: Session = Depends(get_db)):
    """Increment applause/clap counter for an article."""
    count = BlogService.clap_post(db=db, slug=slug)
    return BlogClapResponse(post_id=0, slug=slug, claps_count=count)


# ============================================================================
# Protected Endpoints (Admin & Instructors/Authors)
# ============================================================================

@router.post(
    "",
    response_model=BlogPostResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a blog post (Admin or Instructor)",
)
def create_blog_post(
    data: BlogPostCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Create a new blog article in draft or published status."""
    if current_user.role not in [UserRole.ADMIN, UserRole.INSTRUCTOR]:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only instructors and administrators can author blog posts",
        )
    return BlogService.create_post(db=db, author_id=current_user.id, data=data)


@router.put(
    "/{post_id}",
    response_model=BlogPostResponse,
    summary="Update a blog post (Author or Admin)",
)
def update_blog_post(
    post_id: int,
    data: BlogPostUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Update article content or publish status."""
    return BlogService.update_post(
        db=db,
        post_id=post_id,
        user_id=current_user.id,
        user_role=current_user.role,
        data=data,
    )


@router.delete(
    "/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a blog post (Author or Admin)",
)
def delete_blog_post(
    post_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Soft-delete an article."""
    BlogService.delete_post(
        db=db,
        post_id=post_id,
        user_id=current_user.id,
        user_role=current_user.role,
    )
    return None


@router.post(
    "/categories",
    response_model=BlogCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create blog category (Admin only)",
)
def create_blog_category(
    data: BlogCategoryCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create a new blog category topic."""
    return BlogService.create_category(db=db, data=data)


@router.put(
    "/categories/{category_id}",
    response_model=BlogCategoryResponse,
    summary="Update blog category (Admin only)",
)
def update_blog_category(
    category_id: int,
    data: BlogCategoryUpdate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Update blog category details."""
    return BlogService.update_category(db=db, category_id=category_id, data=data)
