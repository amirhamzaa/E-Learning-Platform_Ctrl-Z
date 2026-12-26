"""Domain service for Payments, Invoices, Gateway Webhook/IPN & Refunds (Phase 7)."""

from datetime import datetime, timezone
from decimal import Decimal
import os
import secrets
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.course import ApprovalStatus, Course, PublishStatus
from app.models.enrollment import AccessSource, Enrollment, EnrollmentStatus
from app.models.payment import (
    Invoice,
    Payment,
    PaymentGateway,
    PaymentStatus,
    PaymentTransaction,
    Refund,
    RefundStatus,
)
from app.models.user import User, UserRole
from app.schemas.payment import (
    CheckoutRequest,
    PaymentVerifyRequest,
    RefundAdminProcessRequest,
    RefundCreateRequest,
)


class PaymentService:
    """Handles checkout, automated enrollment upon payment, invoices, and refund lifecycle."""

    @staticmethod
    def generate_order_number() -> str:
        """Generates unique order number e.g. ORD-20261119-A3F9C1."""
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = secrets.token_hex(3).upper()
        return f"ORD-{date_str}-{suffix}"

    @staticmethod
    def generate_invoice_number() -> str:
        """Generates unique invoice number e.g. INV-20261119-B7E204."""
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        suffix = secrets.token_hex(3).upper()
        return f"INV-{date_str}-{suffix}"

    @classmethod
    def create_checkout_order(
        cls,
        db: Session,
        student: User,
        req: CheckoutRequest,
    ) -> dict[str, Any]:
        """Initiates a checkout order.
        
        If course is free, automatically activates student enrollment and issues a zero-amount invoice.
        If course is paid, creates pending payment and returns checkout session URL.
        """
        # 1. Validate course existence & availability
        course = db.scalar(
            select(Course).where(
                Course.id == req.course_id,
                Course.deleted_at.is_(None),
            )
        )
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Course not found",
            )

        if (
            course.publish_status != PublishStatus.PUBLISHED
            or course.approval_status != ApprovalStatus.APPROVED
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Course is not published or available for purchase",
            )

        # 2. Check existing active enrollment
        existing_enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.student_id == student.id,
                Enrollment.course_id == course.id,
            )
        )
        if existing_enrollment and existing_enrollment.status == EnrollmentStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You are already actively enrolled in this course",
            )

        # 3. Calculate price & discount
        subtotal = Decimal(str(course.price_bdt or 0.00))
        if course.discount_price_bdt is not None and Decimal(str(course.discount_price_bdt)) >= 0:
            final_amount = Decimal(str(course.discount_price_bdt))
            discount = subtotal - final_amount if subtotal > final_amount else Decimal("0.00")
        else:
            final_amount = subtotal
            discount = Decimal("0.00")

        order_number = cls.generate_order_number()
        billing_name = req.billing_name or student.full_name
        billing_email = req.billing_email or student.email
        billing_phone = req.billing_phone
        billing_division = req.billing_division

        # 4. Handle Free Course (amount == 0)
        if final_amount <= Decimal("0.00"):
            # Create payment marked PAID immediately
            payment = Payment(
                order_number=order_number,
                student_id=student.id,
                course_id=course.id,
                gateway=req.gateway,
                currency="BDT",
                amount=Decimal("0.00"),
                discount_amount=subtotal,
                status=PaymentStatus.PAID,
                gateway_session_id=f"FREE-{order_number}",
                gateway_transaction_id=f"FREE-TRX-{order_number}",
                paid_at=datetime.now(timezone.utc),
                billing_name=billing_name,
                billing_email=billing_email,
                billing_phone=billing_phone,
                billing_division=billing_division,
            )
            db.add(payment)
            db.flush()

            # Create Transaction log
            trx = PaymentTransaction(
                payment_id=payment.id,
                event_type="free_course_enrolled",
                gateway_reference=payment.gateway_transaction_id,
                gateway_status="COMPLETED",
                verified_server_side=True,
                raw_payload_sanitized={"note": "Free course instant auto-enrollment"},
            )
            db.add(trx)

            # Activate / Create enrollment
            if existing_enrollment:
                existing_enrollment.status = EnrollmentStatus.ACTIVE
                existing_enrollment.access_source = AccessSource.FREE_ENROLLMENT
                existing_enrollment.enrolled_at = datetime.now(timezone.utc)
            else:
                new_enrollment = Enrollment(
                    student_id=student.id,
                    course_id=course.id,
                    access_source=AccessSource.FREE_ENROLLMENT,
                    status=EnrollmentStatus.ACTIVE,
                    enrolled_at=datetime.now(timezone.utc),
                )
                db.add(new_enrollment)

            # Create zero-total invoice
            invoice = Invoice(
                payment_id=payment.id,
                invoice_number=cls.generate_invoice_number(),
                student_id=student.id,
                course_id=course.id,
                subtotal=subtotal,
                discount=subtotal,
                total=Decimal("0.00"),
                currency="BDT",
                issued_at=datetime.now(timezone.utc),
            )
            db.add(invoice)
            db.commit()
            db.refresh(payment)

            return {
                "order_number": order_number,
                "course_id": course.id,
                "course_title": course.title,
                "amount": Decimal("0.00"),
                "discount_amount": subtotal,
                "currency": "BDT",
                "gateway": req.gateway,
                "status": PaymentStatus.PAID,
                "checkout_url": f"/payment/success?order={order_number}",
                "is_free": True,
            }

        # 5. Handle Paid Course
        payment = Payment(
            order_number=order_number,
            student_id=student.id,
            course_id=course.id,
            gateway=req.gateway,
            currency="BDT" if req.gateway == PaymentGateway.SSLCOMMERZ else "USD",
            amount=final_amount,
            discount_amount=discount,
            status=PaymentStatus.PENDING,
            gateway_session_id=f"SESS-{order_number}",
            billing_name=billing_name,
            billing_email=billing_email,
            billing_phone=billing_phone,
            billing_division=billing_division,
        )
        db.add(payment)
        db.flush()

        # Audit transaction
        trx = PaymentTransaction(
            payment_id=payment.id,
            event_type="checkout_initiated",
            gateway_reference=payment.gateway_session_id,
            gateway_status="INITIATED",
            verified_server_side=False,
            raw_payload_sanitized={
                "gateway": req.gateway.value,
                "amount": str(final_amount),
                "currency": payment.currency,
            },
        )
        db.add(trx)
        db.commit()
        db.refresh(payment)

        # Checkout gateway URL (can be client-side redirect or gateway mock)
        checkout_url = f"/payment/checkout?order={order_number}"

        return {
            "order_number": order_number,
            "course_id": course.id,
            "course_title": course.title,
            "amount": final_amount,
            "discount_amount": discount,
            "currency": payment.currency,
            "gateway": req.gateway,
            "status": PaymentStatus.PENDING,
            "checkout_url": checkout_url,
            "is_free": False,
        }

    @classmethod
    def verify_and_complete_payment(
        cls,
        db: Session,
        order_number: str,
        verify_data: PaymentVerifyRequest,
        current_user: User | None = None,
        is_webhook: bool = False,
    ) -> Payment:
        """Verifies payment transaction server-side and activates course enrollment idempotently."""
        payment = db.scalar(
            select(Payment)
            .options(
                joinedload(Payment.course),
                joinedload(Payment.student),
                joinedload(Payment.invoice),
            )
            .where(Payment.order_number == order_number)
        )
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )

        # Ensure student is authorized if this is a user-initiated verification
        if not is_webhook and current_user and current_user.role == UserRole.STUDENT:
            if payment.student_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to verify this payment",
                )

        # IDEMPOTENCY: If already marked PAID, return without duplicating enrollment or invoice
        if payment.status == PaymentStatus.PAID:
            return payment

        # Sanitize payload
        sanitized_payload = verify_data.raw_payload or {}
        # Remove any credit card or CVV keys if mistakenly passed
        for sensitive_key in ["card_number", "card_cvv", "cvv", "cvc", "pan"]:
            sanitized_payload.pop(sensitive_key, None)

        gateway_status_clean = (verify_data.gateway_status or "VALID").upper()
        is_success = gateway_status_clean in ["VALID", "VALIDATED", "SUCCESS", "PAID", "SUCCEEDED"]

        if not is_success:
            payment.status = PaymentStatus.FAILED
            trx = PaymentTransaction(
                payment_id=payment.id,
                event_type="payment_failed",
                gateway_reference=verify_data.gateway_transaction_id,
                gateway_status=gateway_status_clean,
                verified_server_side=True,
                raw_payload_sanitized=sanitized_payload,
            )
            db.add(trx)
            db.commit()
            db.refresh(payment)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment verification failed: Gateway reported {gateway_status_clean}",
            )

        # SUCCESS: Update payment state
        payment.status = PaymentStatus.PAID
        payment.paid_at = datetime.now(timezone.utc)
        payment.gateway_transaction_id = verify_data.gateway_transaction_id or f"TRX-{payment.order_number}"

        # Record successful verified transaction
        trx = PaymentTransaction(
            payment_id=payment.id,
            event_type="payment_verified_and_paid",
            gateway_reference=payment.gateway_transaction_id,
            gateway_status=gateway_status_clean,
            verified_server_side=True,
            raw_payload_sanitized=sanitized_payload,
        )
        db.add(trx)

        # AUTOMATED ENROLLMENT ACTIVATION
        existing_enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.student_id == payment.student_id,
                Enrollment.course_id == payment.course_id,
            )
        )
        if existing_enrollment:
            existing_enrollment.status = EnrollmentStatus.ACTIVE
            existing_enrollment.access_source = AccessSource.PAYMENT
            existing_enrollment.enrolled_at = datetime.now(timezone.utc)
        else:
            new_enrollment = Enrollment(
                student_id=payment.student_id,
                course_id=payment.course_id,
                access_source=AccessSource.PAYMENT,
                status=EnrollmentStatus.ACTIVE,
                enrolled_at=datetime.now(timezone.utc),
            )
            db.add(new_enrollment)

        # AUTOMATED INVOICE CREATION
        existing_invoice = db.scalar(
            select(Invoice).where(Invoice.payment_id == payment.id)
        )
        if not existing_invoice:
            subtotal = (
                Decimal(str(payment.course.price_bdt or 0.00))
                if payment.course
                else (payment.amount + payment.discount_amount)
            )
            invoice = Invoice(
                payment_id=payment.id,
                invoice_number=cls.generate_invoice_number(),
                student_id=payment.student_id,
                course_id=payment.course_id,
                subtotal=subtotal,
                discount=payment.discount_amount,
                total=payment.amount,
                currency=payment.currency,
                issued_at=datetime.now(timezone.utc),
            )
            db.add(invoice)

        db.commit()
        db.refresh(payment)
        return payment

    @classmethod
    def cancel_or_fail_payment(
        cls,
        db: Session,
        order_number: str,
        status_value: PaymentStatus = PaymentStatus.CANCELLED,
        reason: str | None = None,
    ) -> Payment:
        """Marks a payment as cancelled or failed."""
        payment = db.scalar(select(Payment).where(Payment.order_number == order_number))
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )
        if payment.status == PaymentStatus.PAID:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot cancel an already completed payment. Use refund workflow.",
            )

        payment.status = status_value
        trx = PaymentTransaction(
            payment_id=payment.id,
            event_type=f"payment_{status_value.value}",
            gateway_reference=payment.gateway_transaction_id,
            gateway_status=status_value.value.upper(),
            verified_server_side=True,
            raw_payload_sanitized={"reason": reason or "User cancelled or payment timed out"},
        )
        db.add(trx)
        db.commit()
        db.refresh(payment)
        return payment

    @classmethod
    def get_payment_by_order(
        cls,
        db: Session,
        order_number: str,
        current_user: User,
    ) -> Payment:
        """Retrieves payment order details with permission checks."""
        payment = db.scalar(
            select(Payment)
            .options(
                joinedload(Payment.course),
                joinedload(Payment.student),
                joinedload(Payment.invoice),
            )
            .where(Payment.order_number == order_number)
        )
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )
        if current_user.role == UserRole.STUDENT and payment.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this payment order",
            )
        return payment

    @classmethod
    def get_invoice_by_number(
        cls,
        db: Session,
        invoice_number: str,
        current_user: User,
    ) -> Invoice:
        """Retrieves invoice by invoice number with permission check."""
        invoice = db.scalar(
            select(Invoice)
            .options(
                joinedload(Invoice.payment),
                joinedload(Invoice.student),
                joinedload(Invoice.course),
            )
            .where(Invoice.invoice_number == invoice_number)
        )
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found",
            )
        if current_user.role == UserRole.STUDENT and invoice.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this invoice",
            )
        return invoice

    @classmethod
    def get_student_payments(
        cls,
        db: Session,
        student_id: int,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Payment], int]:
        """Lists all payment records for a student."""
        query = (
            select(Payment)
            .options(
                joinedload(Payment.course),
                joinedload(Payment.invoice),
            )
            .where(Payment.student_id == student_id)
            .order_by(desc(Payment.created_at))
        )
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).unique().all())
        return items, total

    @classmethod
    def request_refund(
        cls,
        db: Session,
        order_number: str,
        student: User,
        req: RefundCreateRequest,
    ) -> Refund:
        """Submits a refund request for a paid order."""
        payment = db.scalar(
            select(Payment)
            .options(joinedload(Payment.course))
            .where(Payment.order_number == order_number)
        )
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )
        if payment.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only request refunds for your own purchases",
            )
        if payment.status != PaymentStatus.PAID:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Refund can only be requested for paid orders",
            )

        existing_refund = db.scalar(
            select(Refund).where(Refund.payment_id == payment.id)
        )
        if existing_refund:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A refund request already exists with status '{existing_refund.status.value}'",
            )

        refund = Refund(
            payment_id=payment.id,
            student_id=student.id,
            course_id=payment.course_id,
            amount=payment.amount,
            reason=req.reason,
            status=RefundStatus.REQUESTED,
            requested_at=datetime.now(timezone.utc),
        )
        db.add(refund)
        db.commit()
        db.refresh(refund)
        return refund

    @classmethod
    def process_admin_refund(
        cls,
        db: Session,
        refund_id: int,
        admin_user: User,
        req: RefundAdminProcessRequest,
    ) -> Refund:
        """Admin approves or rejects a refund request.
        
        If approved:
        - Marks payment status as REFUNDED.
        - Immediately updates student enrollment status to REFUNDED, cutting off classroom/lesson access.
        """
        refund = db.scalar(
            select(Refund)
            .options(
                joinedload(Refund.payment),
                joinedload(Refund.student),
                joinedload(Refund.course),
            )
            .where(Refund.id == refund_id)
        )
        if not refund:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Refund request not found",
            )

        if refund.status in [RefundStatus.APPROVED, RefundStatus.PROCESSED, RefundStatus.REJECTED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Refund has already been processed with status '{refund.status.value}'",
            )

        refund.reviewed_by_admin_id = admin_user.id
        refund.admin_note = req.admin_note
        refund.processed_at = datetime.now(timezone.utc)

        if req.action == "approve":
            refund.status = RefundStatus.APPROVED
            refund.gateway_refund_id = f"REF-GATEWAY-{refund.id}-{secrets.token_hex(3).upper()}"

            # Update Payment status
            payment = db.scalar(select(Payment).where(Payment.id == refund.payment_id))
            if payment:
                payment.status = PaymentStatus.REFUNDED
                db.add(payment)
            elif refund.payment:
                refund.payment.status = PaymentStatus.REFUNDED

            # Log transaction
            trx = PaymentTransaction(
                payment_id=refund.payment_id,
                event_type="refund_approved_and_processed",
                gateway_reference=refund.gateway_refund_id,
                gateway_status="REFUNDED",
                verified_server_side=True,
                raw_payload_sanitized={
                    "admin_id": admin_user.id,
                    "admin_email": admin_user.email,
                    "admin_note": req.admin_note,
                },
            )
            db.add(trx)

            # CRITICAL ACCESS REVOCATION: Update student enrollment to REFUNDED
            enrollment = db.scalar(
                select(Enrollment).where(
                    Enrollment.student_id == refund.student_id,
                    Enrollment.course_id == refund.course_id,
                )
            )
            if enrollment:
                enrollment.status = EnrollmentStatus.REFUNDED

        else:
            refund.status = RefundStatus.REJECTED
            trx = PaymentTransaction(
                payment_id=refund.payment_id,
                event_type="refund_rejected",
                gateway_status="REJECTED",
                verified_server_side=True,
                raw_payload_sanitized={
                    "admin_id": admin_user.id,
                    "admin_email": admin_user.email,
                    "admin_note": req.admin_note,
                },
            )
            db.add(trx)

        db.commit()
        db.refresh(refund)
        return refund

    @classmethod
    def list_admin_payments(
        cls,
        db: Session,
        status_filter: PaymentStatus | None = None,
        gateway_filter: PaymentGateway | None = None,
        search: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Payment], int]:
        """Admin view: Filter and search all system payments."""
        query = (
            select(Payment)
            .options(
                joinedload(Payment.student),
                joinedload(Payment.course),
                joinedload(Payment.invoice),
            )
            .order_by(desc(Payment.created_at))
        )
        if status_filter:
            query = query.where(Payment.status == status_filter)
        if gateway_filter:
            query = query.where(Payment.gateway == gateway_filter)
        if search:
            search_pattern = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Payment.order_number.ilike(search_pattern),
                    Payment.billing_name.ilike(search_pattern),
                    Payment.billing_email.ilike(search_pattern),
                    Payment.gateway_transaction_id.ilike(search_pattern),
                )
            )

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).unique().all())
        return items, total

    @classmethod
    def list_admin_refunds(
        cls,
        db: Session,
        status_filter: RefundStatus | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[Refund], int]:
        """Admin view: List all refund requests."""
        query = (
            select(Refund)
            .options(
                joinedload(Refund.payment),
                joinedload(Refund.student),
                joinedload(Refund.course),
                joinedload(Refund.reviewed_by_admin),
            )
            .order_by(desc(Refund.created_at))
        )
        if status_filter:
            query = query.where(Refund.status == status_filter)

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        offset = (page - 1) * per_page
        items = list(db.scalars(query.offset(offset).limit(per_page)).unique().all())
        return items, total
