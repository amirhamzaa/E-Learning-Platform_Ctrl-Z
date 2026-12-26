"""Public & Admin endpoints for Homepage Hero Image Slider."""

import json
import os
import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.config import settings
from app.models.blog_and_notification import SystemSetting
from app.models.user import User

router = APIRouter(tags=["Hero Slider"])

SLIDER_SETTING_KEY = "hero_slider_images"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _slider_dir() -> Path:
    base = Path(settings.UPLOAD_DIR or "uploads") / "slider"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _read_slides(db: Session) -> list[dict[str, Any]]:
    row = db.query(SystemSetting).filter(SystemSetting.key == SLIDER_SETTING_KEY).first()
    if not row or not row.value:
        return []
    try:
        items = json.loads(row.value)
        return items if isinstance(items, list) else []
    except Exception:
        return []


def _write_slides(db: Session, slides: list[dict[str, Any]]) -> None:
    row = db.query(SystemSetting).filter(SystemSetting.key == SLIDER_SETTING_KEY).first()
    raw = json.dumps(slides)
    if row:
        row.value = raw
    else:
        db.add(
            SystemSetting(
                key=SLIDER_SETTING_KEY,
                value=raw,
                description="Homepage hero image slider items (JSON array).",
            )
        )
    db.commit()


@router.get("/hero-slides", summary="List homepage hero slider images (Public)")
def list_hero_slides(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"success": True, "items": _read_slides(db)}


@router.post(
    "/admin/hero-slides",
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new homepage hero slider image (Admin only)",
)
async def upload_hero_slide(
    file: UploadFile = File(...),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPG, JPEG, PNG, and WEBP images are allowed.",
        )

    content = await file.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image size must be under 8 MB.",
        )

    slide_id = secrets.token_hex(6)
    filename = f"hero-{slide_id}{ext}"
    dest = _slider_dir() / filename
    dest.write_bytes(content)

    slides = _read_slides(db)
    new_slide = {
        "id": slide_id,
        "filename": filename,
        "url": f"/uploads/slider/{filename}",
    }
    slides.append(new_slide)
    _write_slides(db, slides)
    return {"success": True, "item": new_slide, "items": slides}


@router.post(
    "/admin/hero-slides/batch",
    status_code=status.HTTP_201_CREATED,
    summary="Upload multiple homepage hero slider images at once (Admin only)",
)
async def upload_hero_slides_batch(
    files: list[UploadFile] = File(...),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    slides = _read_slides(db)
    added: list[dict[str, Any]] = []

    for file in files:
        ext = os.path.splitext(file.filename or "")[1].lower() or ".jpg"
        if ext not in ALLOWED_EXTENSIONS:
            continue
        content = await file.read()
        if not content or len(content) > 8 * 1024 * 1024:
            continue
        slide_id = secrets.token_hex(6)
        filename = f"hero-{slide_id}{ext}"
        dest = _slider_dir() / filename
        dest.write_bytes(content)
        item = {
            "id": slide_id,
            "filename": filename,
            "url": f"/uploads/slider/{filename}",
        }
        slides.append(item)
        added.append(item)

    if not added:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid images were uploaded (allowed: JPG, JPEG, PNG, WEBP under 8 MB).",
        )

    _write_slides(db, slides)
    return {"success": True, "added": added, "items": slides}


@router.delete(
    "/admin/hero-slides/{slide_id}",
    summary="Delete a homepage hero slider image (Admin only)",
)
def delete_hero_slide(
    slide_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    slides = _read_slides(db)
    target = next((s for s in slides if s.get("id") == slide_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slide not found.")

    remaining = [s for s in slides if s.get("id") != slide_id]
    _write_slides(db, remaining)

    fname = target.get("filename")
    if fname:
        fp = _slider_dir() / fname
        if fp.exists():
            try:
                fp.unlink()
            except Exception:
                pass

    return {"success": True, "items": remaining}
