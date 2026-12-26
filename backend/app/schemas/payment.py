"""Pydantic schemas for Payments, Invoices, Webhooks & Refunds (Phase 7)."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.payment import PaymentGateway, PaymentStatus, RefundStatus


# ============================================================================
# Checkout & Payment Initiation Schemas
# ============================================================================

class CheckoutRequest(BaseModel):
    course_id: int = Field(..., gt=0, examples=[1])
    gateway: PaymentGateway = Field(default=PaymentGateway.SSLCOMMERZ, examples=["sslcommerz"])
    billing_name: str | None = Field(default=None, max_length=255, examples=["Rahim Ahmed"])
    billing_email: EmailStr | None = Field(default=None, examples=["rahim@example.com"])
    billing_phone: str | None = Field(default=None, max_length=50, examples=["+8801712345678"])
    billing_division: str | None = Field(default=None, max_length=100, examples=["Dhaka"])


class CheckoutResponse(BaseModel):
    order_number: str
    course_id: int
    course_title: str
    amount: Decimal
    discount_amount: Decimal
    currency: str
    gateway: PaymentGateway
    status: PaymentStatus
    checkout_url: str
    is_free: bool = False


# ============================================================================
# Payment Verification & Webhook Schemas
# ============================================================================

class PaymentVerifyRequest(BaseModel):
    gateway_transaction_id: str | None = Field(default=None, max_length=255)
    gateway_status: str | None = Field(default="VALID", max_length=50)
    raw_payload: dict[str, Any] | None = None


# ============================================================================
# Invoice Schemas
# ============================================================================

class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    order_number: str | None = None
    course_id: int
    course_title: str | None = None
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    currency: str
    pdf_storage_path: str | None = None
    issued_at: datetime


# ============================================================================
# Payment Detail & History Schemas
# ============================================================================

class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    course_id: int
    course_title: str | None = None
    gateway: PaymentGateway
    currency: str
    amount: Decimal
    discount_amount: Decimal
    status: PaymentStatus
    gateway_session_id: str | None = None
    gateway_transaction_id: str | None = None
    paid_at: datetime | None = None
    billing_name: str | None = None
    billing_email: str | None = None
    billing_phone: str | None = None
    billing_division: str | None = None
    created_at: datetime
    updated_at: datetime
    invoice: InvoiceResponse | None = None


class PaymentListResponse(BaseModel):
    total: int
    page: int
    per_page: int
    items: list[PaymentResponse]


# ============================================================================
# Refund Schemas
# ============================================================================

class RefundCreateRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000, examples=["Accidentally enrolled or duplicate course purchase."])


class RefundAdminProcessRequest(BaseModel):
    action: Literal["approve", "reject"] = Field(..., examples=["approve"])
    admin_note: str | None = Field(default=None, max_length=1000, examples=["Refund approved and processed."])


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: int
    order_number: str | None = None
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    course_id: int
    course_title: str | None = None
    amount: Decimal
    reason: str
    status: RefundStatus
    reviewed_by_admin_id: int | None = None
    reviewed_by_admin_name: str | None = None
    admin_note: str | None = None
    gateway_refund_id: str | None = None
    requested_at: datetime
    processed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RefundListResponse(BaseModel):
    total: int
    page: int
    per_page: int
    items: list[RefundResponse]
