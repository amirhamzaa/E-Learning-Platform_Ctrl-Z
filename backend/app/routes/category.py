
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.sql import get_async_session
from app.models.category import Category
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
)

router = APIRouter(prefix="/categories", tags=["Categories"])


# 1. Create a new category
@router.post(
    "/",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_async_session),
):
    name = payload.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Category name cannot be empty"
        )

    result = await db.exec(
        select(Category).where(Category.name == name)
    )
    existing_category = result.first()

    if existing_category:
        raise HTTPException(
            status_code=409,
            detail="Category already exists"
        )

    category = Category(
        name=name,
        description=payload.description,
    )

    db.add(category)
    await db.commit()
    await db.refresh(category)

    return category


# 2. Get all categories
@router.get("/", response_model=list[CategoryResponse])
async def get_categories(
    db: AsyncSession = Depends(get_async_session),
):
    result = await db.exec(
        select(Category).order_by(Category.id)
    )
    return result.all()


# 3. Get one category by ID
@router.get("/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    category = await db.get(Category, category_id)

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found"
        )

    return category


# 4. Update a category
@router.put("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_async_session),
):
    category = await db.get(Category, category_id)

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found"
        )

    update_data = payload.model_dump(exclude_unset=True)

    if "name" in update_data:
        name = update_data["name"]

        if name is None or not name.strip():
            raise HTTPException(
                status_code=400,
                detail="Category name cannot be empty"
            )

        name = name.strip()

        result = await db.exec(
            select(Category).where(
                Category.name == name,
                Category.id != category_id,
            )
        )

        if result.first():
            raise HTTPException(
                status_code=409,
                detail="Category name already exists"
            )

        update_data["name"] = name

    for key, value in update_data.items():
        setattr(category, key, value)

    # Updated timezone-aware datetime
    category.updated_at = datetime.now(timezone.utc)

    db.add(category)
    await db.commit()
    await db.refresh(category)

    return category


# 5. Delete a category
@router.delete("/{category_id}")
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    category = await db.get(Category, category_id)

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found"
        )

    await db.delete(category)
    await db.commit()

    return {
        "success": True,
        "message": "Category deleted successfully",
    }
