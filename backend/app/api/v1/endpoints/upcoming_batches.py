"""Public, Instructor & Admin endpoints for Upcoming Live Interactive Batches."""

import json
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin, require_instructor
from app.models.blog_and_notification import SystemSetting
from app.models.user import User

router = APIRouter(tags=["Upcoming Batches"])

BATCHES_SETTING_KEY = "upcoming_live_batches"


class UpcomingBatchCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    batch_code: str | None = Field(default=None, max_length=50)
    starts_in: str = Field(default="Starts Soon", max_length=60)
    schedule: str = Field(default="Sat & Tue, 8:00 PM", max_length=100)
    mode: str = Field(default="Live Zoom", max_length=80)
    seats_total: int = Field(default=25, ge=1, le=500)
    seats_filled: int = Field(default=0, ge=0, le=500)
    instructor_name: str | None = Field(default=None, max_length=120)
    instructor_role: str | None = Field(default=None, max_length=120)


def _read_batches(db: Session) -> list[dict[str, Any]]:
    row = db.query(SystemSetting).filter(SystemSetting.key == BATCHES_SETTING_KEY).first()
    if not row or not row.value:
        return []
    try:
        items = json.loads(row.value)
        return items if isinstance(items, list) else []
    except Exception:
        return []


def _write_batches(db: Session, items: list[dict[str, Any]]) -> None:
    row = db.query(SystemSetting).filter(SystemSetting.key == BATCHES_SETTING_KEY).first()
    raw = json.dumps(items)
    if row:
        row.value = raw
    else:
        db.add(
            SystemSetting(
                key=BATCHES_SETTING_KEY,
                value=raw,
                description="Upcoming live interactive batches (JSON array).",
            )
        )
    db.commit()


def _make_batch_record(data: UpcomingBatchCreate, user: User, initial_status: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    user_name = user.profile.full_name if user.profile and user.profile.full_name else user.email
    user_role_label = (
        user.profile.headline if user.profile and user.profile.headline else user.role.value.capitalize()
    )
    filled = min(data.seats_filled, data.seats_total)
    return {
        "id": secrets.token_hex(6),
        "title": data.title.strip(),
        "description": (data.description or "").strip(),
        "batch_code": (data.batch_code or f"SS-{secrets.randbelow(9000) + 1000}").strip(),
        "starts_in": data.starts_in.strip() or "Starts Soon",
        "schedule": data.schedule.strip() or "TBA",
        "mode": data.mode.strip() or "Live Zoom",
        "seats_total": data.seats_total,
        "seats_filled": filled,
        "instructor_name": (data.instructor_name or user_name).strip(),
        "instructor_role": (data.instructor_role or user_role_label).strip(),
        "created_by_user_id": user.id,
        "created_by_role": user.role.value,
        "status": initial_status,  # "pending" | "published" | "rejected"
        "created_at": now,
    }


@router.get("/upcoming-batches", summary="List published upcoming live batches (Public)")
def list_public_upcoming_batches(db: Session = Depends(get_db)) -> dict[str, Any]:
    items = [b for b in _read_batches(db) if b.get("status") == "published"]
    return {"success": True, "items": items}


@router.get(
    "/instructor/upcoming-batches",
    summary="List upcoming batches submitted by the current instructor",
)
def list_instructor_upcoming_batches(
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items = [
        b for b in _read_batches(db) if b.get("created_by_user_id") == current_instructor.id
    ]
    return {"success": True, "items": items}


@router.post(
    "/instructor/upcoming-batches",
    status_code=status.HTTP_201_CREATED,
    summary="Submit an upcoming batch for Admin approval (Instructor)",
)
def create_instructor_upcoming_batch(
    data: UpcomingBatchCreate,
    current_instructor: User = Depends(require_instructor),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    batches = _read_batches(db)
    record = _make_batch_record(data, current_instructor, initial_status="pending")
    batches.insert(0, record)
    _write_batches(db, batches)
    return {"success": True, "item": record, "items": batches}


@router.get(
    "/admin/upcoming-batches",
    summary="List all upcoming batches including pending and rejected (Admin only)",
)
def list_admin_upcoming_batches(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"success": True, "items": _read_batches(db)}


@router.post(
    "/admin/upcoming-batches",
    status_code=status.HTTP_201_CREATED,
    summary="Create and immediately publish an upcoming batch (Admin only)",
)
def create_admin_upcoming_batch(
    data: UpcomingBatchCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    batches = _read_batches(db)
    record = _make_batch_record(data, current_admin, initial_status="published")
    batches.insert(0, record)
    _write_batches(db, batches)
    return {"success": True, "item": record, "items": batches}


@router.post(
    "/admin/upcoming-batches/{batch_id}/approve",
    summary="Approve and publish a pending upcoming batch (Admin only)",
)
def approve_admin_upcoming_batch(
    batch_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    batches = _read_batches(db)
    found = None
    for b in batches:
        if b.get("id") == batch_id:
            b["status"] = "published"
            found = b
            break
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")
    _write_batches(db, batches)
    return {"success": True, "item": found, "items": batches}


@router.post(
    "/admin/upcoming-batches/{batch_id}/reject",
    summary="Reject a pending upcoming batch (Admin only)",
)
def reject_admin_upcoming_batch(
    batch_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    batches = _read_batches(db)
    found = None
    for b in batches:
        if b.get("id") == batch_id:
            b["status"] = "rejected"
            found = b
            break
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")
    _write_batches(db, batches)
    return {"success": True, "item": found, "items": batches}


@router.delete(
    "/admin/upcoming-batches/{batch_id}",
    summary="Delete an upcoming batch (Admin only)",
)
def delete_admin_upcoming_batch(
    batch_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    batches = _read_batches(db)
    remaining = [b for b in batches if b.get("id") != batch_id]
    if len(remaining) == len(batches):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")
    _write_batches(db, remaining)
    return {"success": True, "items": remaining}
