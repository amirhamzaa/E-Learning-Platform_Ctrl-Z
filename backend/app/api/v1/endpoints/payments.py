"""API endpoints for Payments, Checkout, Gateway Webhooks & Invoices (Phase 7)."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_student_or_higher
from app.models.payment import Invoice, Payment, Refund
from app.models.user import User
from app.schemas.payment import (
    CheckoutRequest,
    CheckoutResponse,
    InvoiceResponse,
    PaymentListResponse,
    PaymentResponse,
    PaymentVerifyRequest,
    RefundCreateRequest,
    RefundResponse,
)
from app.services.payment import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments, Checkout & Invoices"])


def serialize_invoice(invoice: Invoice) -> InvoiceResponse:
    """Serializes Invoice ORM model into InvoiceResponse schema."""
    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        order_number=invoice.payment.order_number if invoice.payment else None,
        course_id=invoice.course_id,
        course_title=invoice.course.title if invoice.course else None,
        student_id=invoice.student_id,
        student_name=invoice.student.full_name if invoice.student else None,
        student_email=invoice.student.email if invoice.student else None,
        subtotal=invoice.subtotal,
        discount=invoice.discount,
        total=invoice.total,
        currency=invoice.currency,
        pdf_storage_path=invoice.pdf_storage_path,
        issued_at=invoice.issued_at,
    )


def serialize_payment(payment: Payment) -> PaymentResponse:
    """Serializes Payment ORM model into PaymentResponse schema."""
    inv = None
    if payment.invoice:
        inv = serialize_invoice(payment.invoice)
    return PaymentResponse(
        id=payment.id,
        order_number=payment.order_number,
        student_id=payment.student_id,
        student_name=payment.student.full_name if payment.student else None,
        student_email=payment.student.email if payment.student else None,
        course_id=payment.course_id,
        course_title=payment.course.title if payment.course else None,
        gateway=payment.gateway,
        currency=payment.currency,
        amount=payment.amount,
        discount_amount=payment.discount_amount,
        status=payment.status,
        gateway_session_id=payment.gateway_session_id,
        gateway_transaction_id=payment.gateway_transaction_id,
        paid_at=payment.paid_at,
        billing_name=payment.billing_name,
        billing_email=payment.billing_email,
        billing_phone=payment.billing_phone,
        billing_division=payment.billing_division,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
        invoice=inv,
    )


def serialize_refund(refund: Refund) -> RefundResponse:
    """Serializes Refund ORM model into RefundResponse schema."""
    return RefundResponse(
        id=refund.id,
        payment_id=refund.payment_id,
        order_number=refund.payment.order_number if refund.payment else None,
        student_id=refund.student_id,
        student_name=refund.student.full_name if refund.student else None,
        student_email=refund.student.email if refund.student else None,
        course_id=refund.course_id,
        course_title=refund.course.title if refund.course else None,
        amount=refund.amount,
        reason=refund.reason,
        status=refund.status,
        reviewed_by_admin_id=refund.reviewed_by_admin_id,
        reviewed_by_admin_name=refund.reviewed_by_admin.full_name if refund.reviewed_by_admin else None,
        admin_note=refund.admin_note,
        gateway_refund_id=refund.gateway_refund_id,
        requested_at=refund.requested_at,
        processed_at=refund.processed_at,
        created_at=refund.created_at,
        updated_at=refund.updated_at,
    )


# ============================================================================
# Checkout Endpoints
# ============================================================================

@router.post(
    "/checkout",
    response_model=CheckoutResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initiate course checkout / payment order",
)
def initiate_checkout(
    req: CheckoutRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> CheckoutResponse:
    """Initiates checkout order.
    
    - If course is free, activates enrollment immediately and creates paid receipt.
    - If course is paid, generates order number and gateway session.
    """
    res = PaymentService.create_checkout_order(db, student=current_user, req=req)
    return CheckoutResponse(**res)


@router.post(
    "/verify/{order_number}",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify payment server-side and activate course enrollment",
)
def verify_payment(
    order_number: str,
    req: PaymentVerifyRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> PaymentResponse:
    """Server-side payment verification.
    
    Upon successful verification:
    - Marks payment as PAID
    - Activates student enrollment (status=active, access_source=payment)
    - Automatically issues invoice record
    - Fully idempotent: calling multiple times will not create duplicates
    """
    payment = PaymentService.verify_and_complete_payment(
        db,
        order_number=order_number,
        verify_data=req,
        current_user=current_user,
        is_webhook=False,
    )
    return serialize_payment(payment)


@router.get(
    "/orders/{order_number}",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get payment order details",
)
def get_order_details(
    order_number: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> PaymentResponse:
    """Retrieve payment order by order number."""
    payment = PaymentService.get_payment_by_order(db, order_number=order_number, current_user=current_user)
    return serialize_payment(payment)


@router.get(
    "/invoices/{invoice_number}",
    response_model=InvoiceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get official invoice by invoice number",
)
def get_invoice(
    invoice_number: str,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    """Retrieve invoice details with VAT receipt numbers."""
    invoice = PaymentService.get_invoice_by_number(db, invoice_number=invoice_number, current_user=current_user)
    return serialize_invoice(invoice)


@router.get(
    "/my-history",
    response_model=PaymentListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated student's payment and invoice history",
)
def get_my_payments(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> PaymentListResponse:
    """Returns past orders, payment statuses and issued invoices for the current student."""
    items, total = PaymentService.get_student_payments(
        db, student_id=current_user.id, page=page, per_page=per_page
    )
    return PaymentListResponse(
        total=total,
        page=page,
        per_page=per_page,
        items=[serialize_payment(p) for p in items],
    )


@router.post(
    "/{order_number}/refund-request",
    response_model=RefundResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a refund request for a paid order",
)
def request_refund(
    order_number: str,
    req: RefundCreateRequest,
    current_user: User = Depends(require_student_or_higher),
    db: Session = Depends(get_db),
) -> RefundResponse:
    """Submits a refund request. Admin review required."""
    refund = PaymentService.request_refund(
        db, order_number=order_number, student=current_user, req=req
    )
    return serialize_refund(refund)


# ============================================================================
# Gateway Webhook / IPN Callbacks
# ============================================================================

@router.post(
    "/sslcommerz/ipn",
    status_code=status.HTTP_200_OK,
    summary="SSLCommerz IPN (Instant Payment Notification) listener",
)
async def sslcommerz_ipn(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Handles asynchronous server-to-server IPN callbacks from SSLCommerz."""
    form_data = {}
    try:
        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            form_data = await request.json()
        else:
            form = await request.form()
            form_data = dict(form)
    except Exception:
        pass

    order_number = form_data.get("tran_id") or form_data.get("order_number")
    val_id = form_data.get("val_id") or form_data.get("bank_tran_id")
    gateway_status = form_data.get("status", "VALID")

    if order_number:
        verify_data = PaymentVerifyRequest(
            gateway_transaction_id=str(val_id or order_number),
            gateway_status=str(gateway_status),
            raw_payload=form_data,
        )
        try:
            PaymentService.verify_and_complete_payment(
                db, order_number=str(order_number), verify_data=verify_data, is_webhook=True
            )
        except Exception:
            pass

    return {"status": "SUCCESS", "message": "SSLCommerz IPN received and processed"}


@router.post(
    "/stripe/webhook",
    status_code=status.HTTP_200_OK,
    summary="Stripe payment webhook listener",
)
async def stripe_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Handles asynchronous server-to-server webhook events from Stripe."""
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    event_type = payload.get("type", "")
    data_obj = payload.get("data", {}).get("object", {})

    order_number = (
        data_obj.get("metadata", {}).get("order_number")
        or data_obj.get("client_reference_id")
    )
    payment_intent_id = data_obj.get("id")

    if event_type in ["checkout.session.completed", "payment_intent.succeeded"] and order_number:
        verify_data = PaymentVerifyRequest(
            gateway_transaction_id=str(payment_intent_id or order_number),
            gateway_status="SUCCESS",
            raw_payload=payload,
        )
        try:
            PaymentService.verify_and_complete_payment(
                db, order_number=str(order_number), verify_data=verify_data, is_webhook=True
            )
        except Exception:
            pass

    return {"status": "SUCCESS", "message": "Stripe webhook received"}
