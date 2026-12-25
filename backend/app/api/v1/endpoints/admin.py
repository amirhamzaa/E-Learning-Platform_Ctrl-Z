"""Admin user and role management endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_client_user_agent, get_db, require_admin
from app.models.course import Course, CourseInstructor
from app.models.enrollment import Enrollment
from app.models.payment import Payment, Refund
from app.models.user import AuditLog, User, UserProfile, UserRole, UserStatus
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedMeta, PaginatedResponse
from app.schemas.user import UserDetailResponse, UserStatusUpdateRequest
from app.services.audit import log_security_event

router = APIRouter(prefix="/admin", tags=["Admin"])


class UserRoleUpdateRequest(BaseModel):
    role: str = Field(..., examples=["instructor"])
    reason: str | None = Field(default=None, max_length=255)


@router.get(
    "/users",
    response_model=PaginatedResponse[UserDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="List all users with pagination and filters (Admin only)",
)
def list_users(
    role: str | None = Query(None, description="Filter by role: admin, instructor, student"),
    user_status: str | None = Query(None, alias="status", description="Filter by status: pending_verification, active, suspended, deactivated"),
    search: str | None = Query(None, description="Search by name, email, or public code"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserDetailResponse]:
    """Retrieve platform users with administrative filtering."""
    query = db.query(User).options(joinedload(User.profile))

    if role:
        query = query.filter(User.role == role)
    if user_status:
        query = query.filter(User.status == user_status)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.outerjoin(UserProfile, UserProfile.user_id == User.id).filter(
            or_(
                User.email.ilike(term),
                User.public_code.ilike(term),
                UserProfile.full_name.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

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


@router.patch(
    "/users/{user_id}/status",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Update account status: activate, suspend, or deactivate (Admin only)",
)
def update_user_status(
    user_id: int,
    data: UserStatusUpdateRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Activate, suspend, or deactivate a user account."""
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found.",
        )

    # Protect against self-suspension/deactivation of current admin
    if target_user.id == current_admin.id and data.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate or suspend their own active session.",
        )

    try:
        new_status = UserStatus(data.status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status value '{data.status}'. Allowed: active, suspended, deactivated.",
        )

    old_status = target_user.status.value
    target_user.status = new_status

    log_security_event(
        db,
        action="admin_status_update",
        entity_type="user",
        entity_id=target_user.id,
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        before_state={"status": old_status},
        after_state={"status": new_status.value, "reason": data.reason},
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    db.commit()

    return MessageResponse(
        success=True,
        message=f"Status for user {target_user.email} updated to '{new_status.value}'.",
    )


@router.patch(
    "/users/{user_id}/role",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign or update a user's role: student or instructor (Admin only)",
)
def update_user_role(
    user_id: int,
    data: UserRoleUpdateRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Promote a student to instructor or change an instructor back to student."""
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found.",
        )

    if target_user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot change their own role.",
        )

    if data.role not in (UserRole.STUDENT.value, UserRole.INSTRUCTOR.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Allowed values: 'student', 'instructor'.",
        )

    old_role = target_user.role.value
    new_role = UserRole(data.role)
    target_user.role = new_role

    log_security_event(
        db,
        action="admin_role_update",
        entity_type="user",
        entity_id=target_user.id,
        actor_user_id=current_admin.id,
        actor_role=current_admin.role.value,
        before_state={"role": old_role},
        after_state={"role": new_role.value, "reason": data.reason},
        ip_address=get_client_ip(request),
        user_agent=get_client_user_agent(request),
    )

    db.commit()

    return MessageResponse(
        success=True,
        message=f"Role for {target_user.email} updated from '{old_role}' to '{new_role.value}'.",
    )


@router.get(
    "/users/{user_id}/details",
    status_code=status.HTTP_200_OK,
    summary="Get complete user profile, courses, enrollments, payments, refunds, and activity logs (Admin only)",
)
def get_user_full_details(
    user_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve a comprehensive dossier for a single user."""
    user = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == user_id)
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found.",
        )

    # Role assignment event (when promoted to instructor)
    role_event = (
        db.query(AuditLog)
        .filter(
            AuditLog.entity_type == "user",
            AuditLog.entity_id == user.id,
            AuditLog.action == "admin_role_update",
        )
        .order_by(AuditLog.id.desc())
        .first()
    )

    # Courses assigned to / created by this user
    assigned_course_ids = [
        r[0]
        for r in db.query(CourseInstructor.course_id)
        .filter(CourseInstructor.instructor_id == user.id, CourseInstructor.is_active.is_(True))
        .all()
    ]
    created_courses = (
        db.query(Course)
        .filter(
            Course.deleted_at.is_(None),
            or_(
                Course.created_by_admin_id == user.id,
                Course.id.in_(assigned_course_ids) if assigned_course_ids else False,
            ),
        )
        .order_by(Course.id.desc())
        .all()
    )

    # Enrollments as student
    enrollments = (
        db.query(Enrollment)
        .options(joinedload(Enrollment.course))
        .filter(Enrollment.student_id == user.id)
        .order_by(Enrollment.id.desc())
        .all()
    )

    # Payments & refunds
    payments = (
        db.query(Payment)
        .options(joinedload(Payment.course))
        .filter(Payment.student_id == user.id)
        .order_by(Payment.id.desc())
        .all()
    )
    refunds = (
        db.query(Refund)
        .options(joinedload(Refund.course))
        .filter(Refund.student_id == user.id)
        .order_by(Refund.id.desc())
        .all()
    )

    # Recent activity logs for this user
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.actor_user_id == user.id)
        .order_by(AuditLog.id.desc())
        .limit(100)
        .all()
    )

    return {
        "success": True,
        "user": {
            "id": user.id,
            "public_code": user.public_code,
            "email": user.email,
            "role": user.role.value,
            "status": user.status.value,
            "full_name": user.profile.full_name if user.profile else user.email,
            "phone": user.profile.phone if user.profile else None,
            "headline": user.profile.headline if user.profile else None,
            "bio": user.profile.bio if user.profile else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "email_verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
            "last_role_change_at": role_event.created_at.isoformat() if role_event and role_event.created_at else None,
            "last_role_change_state": role_event.after_state if role_event else None,
        },
        "created_courses": [
            {
                "id": c.id,
                "title": c.title,
                "slug": c.slug,
                "price_bdt": float(c.price_bdt),
                "approval_status": c.approval_status.value,
                "publish_status": c.publish_status.value,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in created_courses
        ],
        "enrollments": [
            {
                "id": e.id,
                "course_id": e.course_id,
                "course_title": e.course.title if e.course else f"Course #{e.course_id}",
                "course_slug": e.course.slug if e.course else None,
                "status": e.status.value,
                "access_source": e.access_source.value,
                "progress_percent": float(e.progress_percent or 0),
                "enrolled_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in enrollments
        ],
        "payments": [
            {
                "id": p.id,
                "order_number": p.order_number,
                "course_title": p.course.title if p.course else f"Course #{p.course_id}",
                "gateway": p.gateway.value,
                "amount": float(p.amount),
                "currency": p.currency,
                "status": p.status.value,
                "paid_at": p.paid_at.isoformat() if p.paid_at else None,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in payments
        ],
        "refunds": [
            {
                "id": r.id,
                "course_title": r.course.title if r.course else f"Course #{r.course_id}",
                "amount": float(r.amount),
                "reason": r.reason,
                "status": r.status.value,
                "requested_at": r.requested_at.isoformat() if r.requested_at else None,
            }
            for r in refunds
        ],
        "activity_logs": [
            {
                "id": log.id,
                "action": log.action,
                "actor_role": log.actor_role,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
    }


@router.get(
    "/audit-logs",
    status_code=status.HTTP_200_OK,
    summary="View security and user activity logs (Admin only)",
)
def get_audit_logs(
    action: str | None = None,
    entity_type: str | None = None,
    actor_id: int | None = None,
    search: str | None = Query(None, description="Search by user name, email, public code, or action"),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve recent security and user activity logs."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if actor_id:
        query = query.filter(AuditLog.actor_user_id == actor_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        matched_user_ids = [
            row[0]
            for row in db.query(User.id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .filter(
                or_(
                    User.email.ilike(term),
                    User.public_code.ilike(term),
                    UserProfile.full_name.ilike(term),
                )
            )
            .all()
        ]
        if matched_user_ids:
            query = query.filter(
                or_(
                    AuditLog.actor_user_id.in_(matched_user_ids),
                    AuditLog.action.ilike(term),
                )
            )
        else:
            query = query.filter(AuditLog.action.ilike(term))

    total = query.count()
    offset = (page - 1) * limit
    logs = query.order_by(AuditLog.id.desc()).offset(offset).limit(limit).all()

    actor_ids = list({log.actor_user_id for log in logs if log.actor_user_id is not None})
    actor_map: dict[int, User] = {}
    if actor_ids:
        actors = (
            db.query(User)
            .options(joinedload(User.profile))
            .filter(User.id.in_(actor_ids))
            .all()
        )
        actor_map = {a.id: a for a in actors}

    return {
        "success": True,
        "total": total,
        "count": len(logs),
        "page": page,
        "limit": limit,
        "items": [
            {
                "id": log.id,
                "actor_user_id": log.actor_user_id,
                "actor_name": (
                    actor_map[log.actor_user_id].profile.full_name
                    if log.actor_user_id in actor_map and actor_map[log.actor_user_id].profile
                    else None
                ),
                "actor_email": (
                    actor_map[log.actor_user_id].email
                    if log.actor_user_id in actor_map
                    else None
                ),
                "actor_public_code": (
                    actor_map[log.actor_user_id].public_code
                    if log.actor_user_id in actor_map
                    else None
                ),
                "actor_role": log.actor_role,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "before_state": log.before_state,
                "after_state": log.after_state,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }
