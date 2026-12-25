"""API endpoints for Admin Payment & Refund Operations (Phase 7)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.api.v1.endpoints.payments import serialize_payment, serialize_refund
from app.models.payment import PaymentGateway, PaymentStatus, RefundStatus
from app.models.user import User
from app.schemas.payment import (
    PaymentListResponse,
    PaymentResponse,
    RefundAdminProcessRequest,
    RefundListResponse,
    RefundResponse,
)
from app.services.payment import PaymentService

router = APIRouter(prefix="/admin", tags=["Admin - Payments & Refunds"])


@router.get(
    "/payments",
    response_model=PaymentListResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: List, filter and search all platform payments",
)
def admin_list_payments(
    status_filter: PaymentStatus | None = Query(None, alias="status"),
    gateway_filter: PaymentGateway | None = Query(None, alias="gateway"),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaymentListResponse:
    """View and search payments across all students, orders, and statuses."""
    items, total = PaymentService.list_admin_payments(
        db,
        status_filter=status_filter,
        gateway_filter=gateway_filter,
        search=search,
        page=page,
        per_page=per_page,
    )
    return PaymentListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_payment(p) for p in items],
    )


@router.get(
    "/refunds",
    response_model=RefundListResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: List all refund requests",
)
def admin_list_refunds(
    status_filter: RefundStatus | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RefundListResponse:
    """List all student refund requests with approval statuses."""
    items, total = PaymentService.list_admin_refunds(
        db,
        status_filter=status_filter,
        page=page,
        per_page=per_page,
    )
    return RefundListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_refund(r) for r in items],
    )


@router.post(
    "/refunds/{refund_id}/process",
    response_model=RefundResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin: Approve or Reject a student refund request",
)
def admin_process_refund(
    refund_id: int,
    req: RefundAdminProcessRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RefundResponse:
    """Process refund decision.
    
    If approved:
    - Marks payment as REFUNDED.
    - Immediately cuts off student course access by setting enrollment status to REFUNDED.
    """
    refund = PaymentService.process_admin_refund(
        db,
        refund_id=refund_id,
        admin_user=current_admin,
        req=req,
    )
    return serialize_refund(refund)
