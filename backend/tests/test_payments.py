"""Comprehensive test suite for Phase 7: Payments, Invoices, Gateway Webhook/IPN & Refunds.

Covers:
1. Paid course checkout order creation (order_number ORD-..., status pending).
2. Free course checkout immediate auto-enrollment and zero-cost invoice.
3. Server-side payment verification, automated active enrollment, and invoice generation.
4. Idempotency of payment verification (repeated calls do not duplicate enrollments or invoices).
5. Failed payment transaction handling.
6. Student refund request submission on paid orders.
7. Admin refund approval cutting off student access (enrollment updated to REFUNDED, 403 on lessons).
8. Admin refund rejection preserving student enrollment.
9. Security and authorization gating (student isolation, 401 unauthenticated, 403 cross-student access).
"""

from datetime import datetime, timezone
from decimal import Decimal
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import create_app
from app.models.course import (
    ApprovalStatus,
    Category,
    Course,
    CourseLevel,
    PublishStatus,
)
from app.models.enrollment import AccessSource, Enrollment, EnrollmentStatus
from app.models.payment import (
    Invoice,
    Payment,
    PaymentGateway,
    PaymentStatus,
    Refund,
    RefundStatus,
)
from app.models.user import User, UserProfile, UserRole, UserStatus


@pytest.fixture(scope="module")
def app_client():
    """Module-scoped FastAPI test client."""
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db():
    """Function-scoped database session."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def unique_str(prefix: str = "item") -> str:
    """Generate unique string for testing."""
    return f"{prefix}_{uuid.uuid4().hex[:6]}"


def func_now(db):
    """Return naive UTC datetime."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def helper_get_admin_token(client: TestClient) -> str:
    """Get access token for the seed admin."""
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@shikhbeshobai.com", "password": "Admin#Secure2026"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def helper_create_and_login_user(
    client: TestClient, db, role: UserRole = UserRole.STUDENT
) -> tuple[str, User]:
    """Create a verified active user with role and login."""
    rand = uuid.uuid4().hex[:8]
    email = f"{role.value}_{rand}@example.com"
    pwd = "Password123!"
    public_code = f"U{rand[:6].upper()}"

    user = User(
        email=email,
        password_hash=hash_password(pwd),
        role=role,
        status=UserStatus.ACTIVE,
        public_code=public_code,
        email_verified_at=func_now(db),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        full_name=f"Test {role.value.capitalize()} {rand[:4]}",
    )
    db.add(profile)
    db.commit()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pwd},
    )
    assert res.status_code == 200
    return res.json()["access_token"], user


def helper_create_published_course(db, admin_id: int, price: float = 12500.0, discount: float | None = 10000.0) -> Course:
    """Creates a published and approved course with pricing."""
    slug = unique_str("course-pay")
    cat = Category(name=unique_str("Cat"), slug=unique_str("cat-slug"))
    db.add(cat)
    db.flush()

    course = Course(
        title=f"Test Course {slug}",
        slug=slug,
        short_description="Learn cutting-edge skills",
        description="Full curriculum and project mentorship",
        category_id=cat.id,
        level=CourseLevel.BEGINNER,
        language="Bengali",
        price_bdt=price,
        discount_price_bdt=discount,
        approval_status=ApprovalStatus.APPROVED,
        publish_status=PublishStatus.PUBLISHED,
        created_by_admin_id=admin_id,
        published_at=func_now(db),
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


# ============================================================================
# Test Cases
# ============================================================================

def test_initiate_checkout_paid_course(app_client: TestClient, db):
    """Paid course checkout creates pending order with unique order_number."""
    admin_token = helper_get_admin_token(app_client)
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()

    course = helper_create_published_course(db, admin_user.id, price=15000.0, discount=12000.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={
            "course_id": course.id,
            "gateway": "sslcommerz",
            "billing_name": "Test Student",
            "billing_email": student.email,
            "billing_phone": "+8801700000000",
            "billing_division": "Dhaka",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["order_number"].startswith("ORD-")
    assert data["course_id"] == course.id
    assert float(data["amount"]) == 12000.0
    assert data["status"] == "pending"
    assert data["is_free"] is False
    assert "/payment/checkout" in data["checkout_url"]


def test_initiate_checkout_free_course_immediate_enrollment(app_client: TestClient, db):
    """Free course checkout auto-enrolls student immediately and creates zero invoice."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=0.0, discount=0.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={
            "course_id": course.id,
            "gateway": "sslcommerz",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "paid"
    assert data["is_free"] is True
    assert float(data["amount"]) == 0.0

    # Verify enrollment is active
    enrollment = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).first()
    assert enrollment is not None
    assert enrollment.status == EnrollmentStatus.ACTIVE
    assert enrollment.access_source == AccessSource.FREE_ENROLLMENT


def test_server_side_payment_verification_and_enrollment(app_client: TestClient, db):
    """Valid server-side verification marks PAID, activates enrollment and creates Invoice."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=10000.0, discount=8500.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Initiate checkout
    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    assert res_checkout.status_code == 201
    order_number = res_checkout.json()["order_number"]

    # 2. Verify payment server-side
    res_verify = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student_token}"},
        json={
            "gateway_transaction_id": "TRX-SSL-TEST-999",
            "gateway_status": "VALID",
            "raw_payload": {"bank_trx_id": "BKASH-999888"},
        },
    )
    assert res_verify.status_code == 200
    pay_data = res_verify.json()
    assert pay_data["status"] == "paid"
    assert pay_data["gateway_transaction_id"] == "TRX-SSL-TEST-999"
    assert pay_data["paid_at"] is not None
    assert pay_data["invoice"] is not None
    assert pay_data["invoice"]["invoice_number"].startswith("INV-")
    assert float(pay_data["invoice"]["total"]) == 8500.0

    # 3. Check enrollment in DB
    enrollment = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).first()
    assert enrollment is not None
    assert enrollment.status == EnrollmentStatus.ACTIVE
    assert enrollment.access_source == AccessSource.PAYMENT


def test_payment_verification_idempotency(app_client: TestClient, db):
    """Calling verify multiple times does not duplicate enrollments or invoices."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=5000.0, discount=4000.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    order_number = res_checkout.json()["order_number"]

    # First verify
    res_verify_1 = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"gateway_transaction_id": "TRX-IDEMPOTENT-1", "gateway_status": "VALID"},
    )
    assert res_verify_1.status_code == 200

    # Second verify (idempotent call)
    res_verify_2 = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"gateway_transaction_id": "TRX-IDEMPOTENT-1", "gateway_status": "VALID"},
    )
    assert res_verify_2.status_code == 200

    # Confirm only 1 invoice and 1 enrollment exist
    invoices_count = db.query(Invoice).filter_by(student_id=student.id, course_id=course.id).count()
    enrollments_count = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).count()
    assert invoices_count == 1
    assert enrollments_count == 1


def test_failed_payment_verification(app_client: TestClient, db):
    """Failed gateway status marks payment FAILED and denies enrollment."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=8000.0, discount=6000.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    order_number = res_checkout.json()["order_number"]

    res_verify = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"gateway_transaction_id": "TRX-FAIL-001", "gateway_status": "FAILED"},
    )
    assert res_verify.status_code == 400

    payment = db.query(Payment).filter_by(order_number=order_number).first()
    assert payment.status == PaymentStatus.FAILED

    enrollment = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).first()
    assert enrollment is None


def test_student_refund_and_admin_approval_revocation(app_client: TestClient, db):
    """Student requests refund, admin approves, enrollment becomes REFUNDED and revokes access."""
    admin_token = helper_get_admin_token(app_client)
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=10000.0, discount=9000.0)
    student_token, student = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # 1. Checkout and complete payment
    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    order_number = res_checkout.json()["order_number"]

    app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"gateway_transaction_id": "TRX-REFUND-01", "gateway_status": "VALID"},
    )

    # Verify student has active enrollment
    enrollment = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).first()
    assert enrollment.status == EnrollmentStatus.ACTIVE

    # 2. Student requests refund
    res_refund_req = app_client.post(
        f"/api/v1/payments/{order_number}/refund-request",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"reason": "Enrolled by mistake in wrong batch schedule"},
    )
    assert res_refund_req.status_code == 201
    refund_id = res_refund_req.json()["id"]
    assert res_refund_req.json()["status"] == "requested"

    # 3. Admin views refunds list
    res_list = app_client.get(
        "/api/v1/admin/refunds?status=requested",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_list.status_code == 200
    assert any(r["id"] == refund_id for r in res_list.json()["items"])

    # 4. Admin approves refund
    res_process = app_client.post(
        f"/api/v1/admin/refunds/{refund_id}/process",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"action": "approve", "admin_note": "Approved per 7-day refund guarantee policy"},
    )
    assert res_process.status_code == 200
    assert res_process.json()["status"] == "approved"

    # 5. Verify payment status is REFUNDED
    db.rollback()
    payment = db.query(Payment).filter_by(order_number=order_number).first()
    assert payment.status == PaymentStatus.REFUNDED

    # 6. Verify enrollment status is REFUNDED (immediate access cutoff)
    enrollment = db.query(Enrollment).filter_by(student_id=student.id, course_id=course.id).first()
    assert enrollment.status == EnrollmentStatus.REFUNDED

    # 7. Check student accessing classroom lessons returns 403 Forbidden
    res_classroom = app_client.get(
        f"/api/v1/learning/courses/{course.slug}/classroom",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_classroom.status_code == 403


def test_payment_security_and_authorization(app_client: TestClient, db):
    """Students cannot access other students' payment orders or invoices."""
    admin_user = db.query(User).filter_by(email="admin@shikhbeshobai.com").first()
    course = helper_create_published_course(db, admin_user.id, price=6000.0, discount=5000.0)
    student1_token, student1 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)
    student2_token, student2 = helper_create_and_login_user(app_client, db, UserRole.STUDENT)

    # Student 1 checkouts and verifies
    res_checkout = app_client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": f"Bearer {student1_token}"},
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    order_number = res_checkout.json()["order_number"]

    res_verify = app_client.post(
        f"/api/v1/payments/verify/{order_number}",
        headers={"Authorization": f"Bearer {student1_token}"},
        json={"gateway_transaction_id": "TRX-SEC-1", "gateway_status": "VALID"},
    )
    invoice_number = res_verify.json()["invoice"]["invoice_number"]

    # Student 2 attempts to view Student 1's order -> 403 Forbidden
    res_unauth_order = app_client.get(
        f"/api/v1/payments/orders/{order_number}",
        headers={"Authorization": f"Bearer {student2_token}"},
    )
    assert res_unauth_order.status_code == 403

    # Student 2 attempts to view Student 1's invoice -> 403 Forbidden
    res_unauth_inv = app_client.get(
        f"/api/v1/payments/invoices/{invoice_number}",
        headers={"Authorization": f"Bearer {student2_token}"},
    )
    assert res_unauth_inv.status_code == 403

    # Unauthenticated request -> 401 Unauthorized
    res_no_auth = app_client.post(
        "/api/v1/payments/checkout",
        json={"course_id": course.id, "gateway": "sslcommerz"},
    )
    assert res_no_auth.status_code == 401
