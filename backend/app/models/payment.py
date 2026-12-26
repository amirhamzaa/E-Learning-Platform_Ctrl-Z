"""SQLAlchemy models for Payments, Gateway Transactions, Invoices & Refunds (Phase 7).

Enforces:
- Idempotent order tracking with unique order numbers.
- Dual gateway support: SSLCommerz (bKash, Nagad, Rocket, local cards) and Stripe (international cards).
- Server-side verification ledger (PaymentTransaction) without persisting sensitive card/CVV data.
- Automated invoice generation upon successful payment verification.
- Automatic active enrollment activation upon payment.
- Formal refund request & Admin review workflow that revokes access if approved.
"""

from datetime import datetime, timezone
import enum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.course import Course


class PaymentGateway(str, enum.Enum):
    """Payment processor / gateway identifier."""

    SSLCOMMERZ = "sslcommerz"
    STRIPE = "stripe"


class PaymentStatus(str, enum.Enum):
    """Order transaction status."""

    PENDING = "pending"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class RefundStatus(str, enum.Enum):
    """Refund claim evaluation status."""

    REQUESTED = "requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    PROCESSED = "processed"
    FAILED = "failed"


# ============================================================================
# 1. Payment Order Model
# ============================================================================

class Payment(Base, TimestampMixin):
    """Official course purchase order and financial transaction ledger."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    gateway: Mapped[PaymentGateway] = mapped_column(
        Enum(PaymentGateway, values_callable=lambda obj: [e.value for e in obj]),
        default=PaymentGateway.SSLCOMMERZ,
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), default="BDT", nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    discount_amount: Mapped[float] = mapped_column(Numeric(10, 2), default=0.00, nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    gateway_session_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gateway_transaction_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Billing metadata
    billing_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    billing_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    billing_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    billing_division: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    transactions: Mapped[list["PaymentTransaction"]] = relationship(
        "PaymentTransaction",
        back_populates="payment",
        cascade="all, delete-orphan",
    )
    invoice: Mapped["Invoice | None"] = relationship(
        "Invoice",
        back_populates="payment",
        uselist=False,
        cascade="all, delete-orphan",
    )
    refunds: Mapped[list["Refund"]] = relationship(
        "Refund",
        back_populates="payment",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_payments_student_status", "student_id", "status"),
        Index("ix_payments_gateway_trx", "gateway", "gateway_transaction_id"),
    )


# ============================================================================
# 2. Payment Transaction (Audit & Webhook Ledger)
# ============================================================================

class PaymentTransaction(Base, TimestampMixin):
    """Immutable log of gateway callbacks, verification events, and webhooks."""

    __tablename__ = "payment_transactions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("payments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "init", "ipn", "webhook", "verify", "refund"
    gateway_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gateway_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    verified_server_side: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_payload_sanitized: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Relationships
    payment: Mapped["Payment"] = relationship("Payment", back_populates="transactions")

    __table_args__ = (
        Index("ix_trx_payment_created", "payment_id", "created_at"),
    )


# ============================================================================
# 3. Invoice Model
# ============================================================================

class Invoice(Base, TimestampMixin):
    """Formal invoice / VAT receipt generated upon successful payment verification."""

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("payments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    subtotal: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    discount: Mapped[float] = mapped_column(Numeric(10, 2), default=0.00, nullable=False)
    total: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="BDT", nullable=False)
    pdf_storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    # Relationships
    payment: Mapped["Payment"] = relationship("Payment", back_populates="invoice")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])


# ============================================================================
# 4. Refund Model
# ============================================================================

class Refund(Base, TimestampMixin):
    """Student refund request and administrative evaluation."""

    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("payments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RefundStatus] = mapped_column(
        Enum(RefundStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=RefundStatus.REQUESTED,
        nullable=False,
        index=True,
    )
    reviewed_by_admin_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    gateway_refund_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    # Relationships
    payment: Mapped["Payment"] = relationship("Payment", back_populates="refunds")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
    course: Mapped["Course"] = relationship("Course", foreign_keys=[course_id])
    reviewed_by_admin: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by_admin_id])
    reviewer: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by_admin_id], overlaps="reviewed_by_admin")

    __table_args__ = (
        Index("ix_refunds_payment_status", "payment_id", "status"),
        Index("ix_refunds_student_status", "student_id", "status"),
    )


# Late import User for relationships
from app.models.user import User  # noqa: E402
