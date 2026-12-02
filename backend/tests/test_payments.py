"""
Comprehensive security and reliability tests for Razorpay payment integration in ShopMate AI.

Covers Task 14 & Task 14.1 requirements:
  - Financial precision and paise conversion (Decimal-safe)
  - Constant-time HMAC-SHA256 signature verification
  - Invalid signature causes NO database mutation
  - Server-side entity cross-checking (ID, Order ID, Amount, Currency, Status)
  - Authorized payment is NOT marked PAID (only captured is PAID)
  - Database uniqueness constraints on (provider, razorpay_order_id) and razorpay_payment_id
  - Order cancellation and payment race conditions (serialization with row locks)
  - Webhook deduplication, concurrency safety, and signature validation
  - Non-destructive payment retries without duplicate ShopMate orders
"""

import hashlib
import hmac
import json
import threading
import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.order import Order, OrderItem, ShippingAddress
from app.models.sqlalchemy.payment import PaymentAttempt, PaymentWebhookEvent
from app.models.sqlalchemy.product import Product, ProductSize
from app.models.sqlalchemy.user import User
from app.services.order_service import OrderService

TEST_KEY_ID = "rzp_test_mockkey123"
TEST_KEY_SECRET = "mock_secret_key_456"
TEST_WEBHOOK_SECRET = "mock_webhook_secret_789"


@pytest.fixture
def client():
    return TestClient(app)


def create_test_user(client: TestClient, prefix: str = "pay_user"):
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    password = f"PayPass!_{suffix}"

    reg = client.post(
        "/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Pay",
            "last_name": "Tester",
        },
    )
    assert reg.status_code == 201
    user_data = reg.json()
    user_uuid = user_data.get("uuid") or user_data.get("id")

    login = client.post("/token", data={"username": email, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]

    return {
        "email": email,
        "uuid": user_uuid,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def cleanup_user(email: str):
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user:
            db.query(PaymentAttempt).filter(
                PaymentAttempt.order.has(user_id=user.uuid)
            ).delete(synchronize_session=False)
            db.query(Cart_Item).filter(
                Cart_Item.cart.has(user_id=user.uuid)
            ).delete(synchronize_session=False)
            db.query(Cart).filter(Cart.user_id == user.uuid).delete(
                synchronize_session=False
            )
            db.query(OrderItem).filter(
                OrderItem.order.has(user_id=user.uuid)
            ).delete(synchronize_session=False)
            db.query(Order).filter(Order.user_id == user.uuid).delete(
                synchronize_session=False
            )
            db.query(ShippingAddress).filter(
                ShippingAddress.user_id == user.uuid
            ).delete(synchronize_session=False)
            db.delete(user)
            db.commit()
    finally:
        db.close()


def create_helper_order(db: Session, user_uuid: str, total: Decimal = Decimal("1500.00")) -> Order:
    order = Order(
        order_uuid=uuid.uuid4(),
        order_number=f"ORD-TEST-{uuid.uuid4().hex[:8].upper()}",
        user_id=user_uuid,
        subtotal=total,
        discount_amount=Decimal("0.00"),
        shipping_charge=Decimal("0.00"),
        tax_amount=Decimal("0.00"),
        final_total=total,
        shipping_address_snapshot={
            "full_name": "Pay Tester",
            "address_line1": "100 Gateway Way",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560001",
            "country": "India",
            "phone": "+919876543210",
        },
        order_status="PENDING",
        payment_status="PENDING",
        idempotency_key=f"idem_{uuid.uuid4().hex}",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def make_valid_signature(order_id: str, payment_id: str, secret: str = TEST_KEY_SECRET) -> str:
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def make_webhook_signature(body: bytes, secret: str = TEST_WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


# ===========================================================================
# 1. Payment Order Creation Tests
# ===========================================================================

@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_1_create_payment_order_success(mock_rzp, client):
    """Creating a Razorpay payment order returns exact amount in paise and creates PENDING attempt."""
    user = create_test_user(client, "pay_t1")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("2499.50"))

        mock_client_instance = MagicMock()
        mock_client_instance.order.create.return_value = {
            "id": "order_rzp_mock_12345",
            "amount": 249950,
            "currency": "INR",
            "receipt": order.order_number,
        }
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["key_id"] == TEST_KEY_ID
        assert data["razorpay_order_id"] == "order_rzp_mock_12345"
        assert data["amount_in_paise"] == 249950
        assert data["currency"] == "INR"
        assert data["order_number"] == order.order_number
        assert "payment_uuid" in data

        attempt = db.query(PaymentAttempt).filter(PaymentAttempt.order_id == order.id).first()
        assert attempt is not None
        assert attempt.status == "PENDING"
        assert attempt.provider == "razorpay"
        assert attempt.razorpay_order_id == "order_rzp_mock_12345"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_2_create_payment_order_ownership_enforcement(client):
    """User B cannot create a payment order for User A's order."""
    user_a = create_test_user(client, "pay_owner")
    user_b = create_test_user(client, "pay_intruder")
    db = get_db_session()
    try:
        order = create_helper_order(db, user_a["uuid"])
        resp = client.post(
            "/payments/create-order",
            headers=user_b["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp.status_code == 404
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


def test_3_create_payment_order_unauthenticated(client):
    """Anonymous requests are rejected with 401."""
    resp = client.post("/payments/create-order", json={"order_id": "123"})
    assert resp.status_code == 401


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_4_create_payment_order_cancelled_order_rejected(client):
    """Cannot create payment for a CANCELLED order (409 Conflict)."""
    user = create_test_user(client, "pay_canc")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        order.order_status = "CANCELLED"
        db.commit()

        resp = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp.status_code == 409
        assert "CANCELLED" in resp.json()["detail"]
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_5_create_payment_order_already_paid_rejected(client):
    """Cannot create payment for an already PAID order (409 Conflict)."""
    user = create_test_user(client, "pay_paid")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        order.payment_status = "PAID"
        db.commit()

        resp = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp.status_code == 409
        assert "PAID" in resp.json()["detail"]
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_6_create_payment_order_idempotent_pending(mock_rzp, client):
    """If a PENDING attempt already exists, returns existing attempt without creating a new one."""
    user = create_test_user(client, "pay_idem")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1000.00"))

        mock_client_instance = MagicMock()
        mock_client_instance.order.create.return_value = {
            "id": "order_rzp_mock_existing",
            "amount": 100000,
            "currency": "INR",
            "receipt": order.order_number,
        }
        mock_rzp.return_value = mock_client_instance

        resp1 = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp1.status_code == 200

        resp2 = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp2.status_code == 200

        assert resp1.json()["razorpay_order_id"] == resp2.json()["razorpay_order_id"]
        assert mock_client_instance.order.create.call_count == 1
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_7_create_payment_order_gateway_error(mock_rzp, client):
    """If Razorpay SDK throws an exception, returns 502 Bad Gateway."""
    user = create_test_user(client, "pay_gwerr")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        mock_client_instance = MagicMock()
        mock_client_instance.order.create.side_effect = Exception("Network timeout to Razorpay")
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp.status_code == 502
    finally:
        cleanup_user(user["email"])
        db.close()


# ===========================================================================
# 2. Payment Verification & Capture Tests
# ===========================================================================

@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_8_verify_payment_success(mock_rzp, client):
    """Valid HMAC signature + matching amount & currency + captured status marks attempt and order PAID."""
    user = create_test_user(client, "pay_v_succ")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1500.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_1",
            amount=Decimal("1500.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_mock_success_1"
        valid_sig = make_valid_signature("order_rzp_ver_1", rzp_payment_id)

        mock_client_instance = MagicMock()
        mock_client_instance.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_ver_1",
            "amount": 150000,
            "currency": "INR",
            "status": "captured",
        }
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_1",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["verified"] is True
        assert data["payment_status"] == "PAID"
        assert data["order_status"] == "PENDING"

        db.refresh(order)
        db.refresh(attempt)
        assert order.payment_status == "PAID"
        assert attempt.status == "PAID"
        assert attempt.razorpay_payment_id == rzp_payment_id
        assert attempt.verified_at is not None
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_9_verify_payment_invalid_signature_does_not_mutate_db(client):
    """Invalid signature rejected with 400 Bad Request; MUST NOT mutate attempt or order state."""
    user = create_test_user(client, "pay_v_badsig")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_badsig",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_badsig",
                "razorpay_payment_id": "pay_fake_123",
                "razorpay_signature": "invalidsignature0000000000000000000000000000000000000000",
            },
        )
        assert resp.status_code == 400
        assert "signature verification failed" in resp.json()["detail"].lower()

        # Database state MUST remain strictly uncorrupted
        db.refresh(attempt)
        db.refresh(order)
        assert attempt.status == "PENDING"
        assert attempt.razorpay_payment_id is None
        assert order.payment_status == "PENDING"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_10_verify_payment_amount_mismatch(mock_rzp, client):
    """Amount from gateway does not match order final total -> 400 Bad Request."""
    user = create_test_user(client, "pay_v_tamper")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("5000.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_tamper",
            amount=Decimal("5000.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_tamper_1"
        valid_sig = make_valid_signature("order_rzp_ver_tamper", rzp_payment_id)

        mock_client_instance = MagicMock()
        mock_client_instance.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_ver_tamper",
            "amount": 100,  # 1 INR instead of 5000 INR
            "currency": "INR",
            "status": "captured",
        }
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_tamper",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 400
        assert "amount" in resp.json()["detail"].lower()
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_11_verify_payment_currency_mismatch(mock_rzp, client):
    """Currency from gateway does not match INR -> 400 Bad Request."""
    user = create_test_user(client, "pay_v_cur")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1000.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_cur",
            amount=Decimal("1000.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_cur_1"
        valid_sig = make_valid_signature("order_rzp_ver_cur", rzp_payment_id)

        mock_client_instance = MagicMock()
        mock_client_instance.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_ver_cur",
            "amount": 100000,
            "currency": "USD",  # mismatch
            "status": "captured",
        }
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_cur",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 400
        assert "currency" in resp.json()["detail"].lower()
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_12_verify_payment_ownership_enforcement(client):
    """User B cannot verify a payment attempt belonging to User A."""
    user_a = create_test_user(client, "pay_va")
    user_b = create_test_user(client, "pay_vb")
    db = get_db_session()
    try:
        order = create_helper_order(db, user_a["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_owner",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        valid_sig = make_valid_signature("order_rzp_ver_owner", "pay_valid_ownership")
        resp = client.post(
            "/payments/verify",
            headers=user_b["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_owner",
                "razorpay_payment_id": "pay_valid_ownership",
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 403
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
def test_13_verify_payment_idempotent(client):
    """Calling verify on an already PAID attempt returns 200 without error."""
    user = create_test_user(client, "pay_v_idem")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        order.payment_status = "PAID"
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_already_paid",
            razorpay_payment_id="pay_already_paid_1",
            amount=order.final_total,
            currency="INR",
            status="PAID",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        valid_sig = make_valid_signature("order_rzp_ver_already_paid", "pay_already_paid_1")
        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_already_paid",
                "razorpay_payment_id": "pay_already_paid_1",
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["verified"] is True
        assert data["payment_status"] == "PAID"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_14_verify_payment_on_cancelled_order_marks_refund_required(mock_rzp, client):
    """Payment verified after order was cancelled marks status as REFUND_REQUIRED, not PAID on order."""
    user = create_test_user(client, "pay_v_late")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1500.00"))
        order.order_status = "CANCELLED"
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_late",
            amount=Decimal("1500.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_late_1"
        valid_sig = make_valid_signature("order_rzp_ver_late", rzp_payment_id)

        mock_client_instance = MagicMock()
        mock_client_instance.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_ver_late",
            "amount": 150000,
            "currency": "INR",
            "status": "captured",
        }
        mock_rzp.return_value = mock_client_instance

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_late",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["payment_status"] == "REFUND_REQUIRED"

        db.refresh(order)
        db.refresh(attempt)
        assert order.payment_status == "REFUND_REQUIRED"
        assert attempt.status == "REFUND_REQUIRED"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_15_authorized_payment_is_not_marked_paid(mock_rzp, client):
    """An authorized but uncaptured payment must NOT be marked PAID on Order."""
    user = create_test_user(client, "pay_v_auth")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1200.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_ver_auth",
            amount=Decimal("1200.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_auth_1"
        valid_sig = make_valid_signature("order_rzp_ver_auth", rzp_payment_id)

        mock_client = MagicMock()
        mock_client.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_ver_auth",
            "amount": 120000,
            "currency": "INR",
            "status": "authorized",  # uncaptured
        }
        mock_rzp.return_value = mock_client

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_ver_auth",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["verified"] is False
        assert data["payment_status"] == "AUTHORIZED"

        db.refresh(order)
        db.refresh(attempt)
        # Order is NOT PAID!
        assert order.payment_status == "PENDING"
        assert attempt.status == "AUTHORIZED"
    finally:
        cleanup_user(user["email"])
        db.close()


# ===========================================================================
# 3. Payment Status Query Tests
# ===========================================================================

def test_16_get_payment_status_success(client):
    """Owner can query payment attempt status without exposing secrets or signatures."""
    user = create_test_user(client, "pay_status_ok")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_stat_1",
            amount=order.final_total,
            currency="INR",
            status="PAID",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)

        resp = client.get(f"/payments/{attempt.payment_uuid}", headers=user["headers"])
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "PAID"
        assert data["order_number"] == order.order_number
        assert "razorpay_signature" not in data
    finally:
        cleanup_user(user["email"])
        db.close()


def test_17_get_payment_status_ownership_enforcement(client):
    """User B cannot view User A's payment status."""
    user_a = create_test_user(client, "pay_sta")
    user_b = create_test_user(client, "pay_stb")
    db = get_db_session()
    try:
        order = create_helper_order(db, user_a["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_stat_owner",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)

        resp = client.get(f"/payments/{attempt.payment_uuid}", headers=user_b["headers"])
        assert resp.status_code == 403
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


def test_18_get_payment_status_not_found(client):
    """Non-existent payment UUID returns 404."""
    user = create_test_user(client, "pay_st_404")
    try:
        random_uuid = str(uuid.uuid4())
        resp = client.get(f"/payments/{random_uuid}", headers=user["headers"])
        assert resp.status_code == 404
    finally:
        cleanup_user(user["email"])


# ===========================================================================
# 4. Webhook Security & Idempotency Tests
# ===========================================================================

@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_19_webhook_payment_captured(client):
    """Webhook payment.captured transitions attempt and order to PAID."""
    user = create_test_user(client, "pay_wh_capt")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_1",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        webhook_payload = {
            "id": f"evt_{uuid.uuid4().hex}",
            "event": "payment.captured",
            "created_at": 1700000000,
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_rzp_wh_captured_1",
                        "order_id": "order_rzp_wh_1",
                        "amount": int(order.final_total * 100),
                        "currency": "INR",
                        "status": "captured",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        resp = client.post(
            "/payments/webhook",
            data=body_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Razorpay-Signature": sig,
                "X-Razorpay-Event-Id": webhook_payload["id"],
            },
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "processed"

        db.refresh(order)
        db.refresh(attempt)
        assert order.payment_status == "PAID"
        assert attempt.status == "PAID"
        assert attempt.razorpay_payment_id == "pay_rzp_wh_captured_1"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_20_webhook_payment_failed_does_not_cancel_order(client):
    """Webhook payment.failed marks attempt as FAILED, leaving order as PENDING so customer can retry."""
    user = create_test_user(client, "pay_wh_fail")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_fail",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        webhook_payload = {
            "id": f"evt_{uuid.uuid4().hex}",
            "event": "payment.failed",
            "created_at": 1700000001,
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_rzp_wh_failed_1",
                        "order_id": "order_rzp_wh_fail",
                        "amount": int(order.final_total * 100),
                        "currency": "INR",
                        "status": "failed",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        resp = client.post(
            "/payments/webhook",
            data=body_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Razorpay-Signature": sig,
                "X-Razorpay-Event-Id": webhook_payload["id"],
            },
        )
        assert resp.status_code == 200

        db.refresh(order)
        db.refresh(attempt)
        assert attempt.status == "FAILED"
        assert order.payment_status == "PENDING"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_21_webhook_deduplication(client):
    """Duplicate delivery of the same webhook event is processed exactly once."""
    user = create_test_user(client, "pay_wh_dedup")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_dedup",
            amount=order.final_total,
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        event_id = f"evt_dedup_{uuid.uuid4().hex}"
        webhook_payload = {
            "id": event_id,
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_rzp_dedup_1",
                        "order_id": "order_rzp_wh_dedup",
                        "amount": int(order.final_total * 100),
                        "currency": "INR",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        headers = {
            "Content-Type": "application/json",
            "X-Razorpay-Signature": sig,
            "X-Razorpay-Event-Id": event_id,
        }

        # First delivery
        resp1 = client.post("/payments/webhook", data=body_bytes, headers=headers)
        assert resp1.status_code == 200
        assert resp1.json()["status"] == "processed"

        # Duplicate delivery
        resp2 = client.post("/payments/webhook", data=body_bytes, headers=headers)
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "already_processed"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_22_webhook_invalid_signature_causes_no_database_mutation(client):
    """Webhook with invalid signature returns 400 Bad Request and causes NO database mutation."""
    event_id = f"evt_bad_{uuid.uuid4().hex}"
    body_bytes = json.dumps({"id": event_id, "event": "payment.captured"}).encode("utf-8")
    resp = client.post(
        "/payments/webhook",
        data=body_bytes,
        headers={"Content-Type": "application/json", "X-Razorpay-Signature": "invalidsignature"},
    )
    assert resp.status_code == 400

    db = get_db_session()
    try:
        recorded = db.query(PaymentWebhookEvent).filter(PaymentWebhookEvent.event_id == event_id).first()
        assert recorded is None
    finally:
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_23_webhook_late_failure_cannot_downgrade_paid(client):
    """A failed webhook event arriving after payment.captured cannot downgrade PAID status."""
    user = create_test_user(client, "pay_wh_latefail")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        order.payment_status = "PAID"
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_latefail",
            razorpay_payment_id="pay_rzp_latefail_1",
            amount=order.final_total,
            currency="INR",
            status="PAID",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        webhook_payload = {
            "id": f"evt_{uuid.uuid4().hex}",
            "event": "payment.failed",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_rzp_latefail_1",
                        "order_id": "order_rzp_wh_latefail",
                        "amount": int(order.final_total * 100),
                        "currency": "INR",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        resp = client.post(
            "/payments/webhook",
            data=body_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Razorpay-Signature": sig,
                "X-Razorpay-Event-Id": webhook_payload["id"],
            },
        )
        assert resp.status_code == 200

        db.refresh(order)
        db.refresh(attempt)
        assert attempt.status == "PAID"
        assert order.payment_status == "PAID"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_24_webhook_tampered_amount_does_not_mark_paid(client):
    """Webhook with amount mismatch does not mark order PAID."""
    user = create_test_user(client, "pay_wh_tamper")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("3000.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_tamper",
            amount=Decimal("3000.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        webhook_payload = {
            "id": f"evt_{uuid.uuid4().hex}",
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_tamper_1",
                        "order_id": "order_rzp_wh_tamper",
                        "amount": 100,  # 1 INR instead of 3000 INR
                        "currency": "INR",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        resp = client.post(
            "/payments/webhook",
            data=body_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Razorpay-Signature": sig,
                "X-Razorpay-Event-Id": webhook_payload["id"],
            },
        )
        assert resp.status_code == 200

        db.refresh(order)
        db.refresh(attempt)
        assert order.payment_status == "PENDING"
        assert attempt.status == "FAILED"
    finally:
        cleanup_user(user["email"])
        db.close()


# ===========================================================================
# 5. Gateway Constraints & Retry Integrity Tests
# ===========================================================================

def test_25_duplicate_gateway_order_id_constraint_rejected(client):
    """Database unique constraint on (provider, razorpay_order_id) rejects duplicates."""
    user = create_test_user(client, "pay_uq")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])

        attempt1 = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_duplicate_check",
            amount=Decimal("100.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt1)
        db.commit()

        attempt2 = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_duplicate_check",
            amount=Decimal("100.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt2)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_26_retry_flow_preserves_failed_attempt(mock_rzp, client):
    """Retrying payment after a failure creates a new attempt and preserves original failed record."""
    user = create_test_user(client, "pay_retry")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("2000.00"))

        mock_client = MagicMock()
        mock_client.order.create.side_effect = [
            {"id": "order_rzp_attempt_1", "amount": 200000, "currency": "INR", "receipt": order.order_number},
            {"id": "order_rzp_attempt_2", "amount": 200000, "currency": "INR", "receipt": order.order_number},
        ]
        mock_rzp.return_value = mock_client

        # Attempt 1
        resp1 = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp1.status_code == 200
        rzp_order_1 = resp1.json()["razorpay_order_id"]

        # Attempt 1 fails at gateway
        valid_sig_1 = make_valid_signature(rzp_order_1, "pay_f1")
        mock_client.payment.fetch.return_value = {
            "id": "pay_f1",
            "order_id": rzp_order_1,
            "amount": 200000,
            "currency": "INR",
            "status": "failed",
            "error_description": "Insufficient funds in bank account",
        }
        client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": rzp_order_1,
                "razorpay_payment_id": "pay_f1",
                "razorpay_signature": valid_sig_1,
            },
        )

        # Attempt 2: retry on SAME order
        resp2 = client.post(
            "/payments/create-order",
            headers=user["headers"],
            json={"order_id": str(order.id)},
        )
        assert resp2.status_code == 200
        rzp_order_2 = resp2.json()["razorpay_order_id"]
        assert rzp_order_2 == "order_rzp_attempt_2"

        # Attempt 2 succeeds
        valid_sig_2 = make_valid_signature(rzp_order_2, "pay_s2")
        mock_client.payment.fetch.return_value = {
            "id": "pay_s2",
            "order_id": rzp_order_2,
            "amount": 200000,
            "currency": "INR",
            "status": "captured",
        }
        succ_resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": rzp_order_2,
                "razorpay_payment_id": "pay_s2",
                "razorpay_signature": valid_sig_2,
            },
        )
        assert succ_resp.status_code == 200

        # Exactly 1 ShopMate order
        assert db.query(Order).filter(Order.id == order.id).count() == 1

        # Both attempts preserved in audit history
        attempts = db.query(PaymentAttempt).filter(PaymentAttempt.order_id == order.id).all()
        assert len(attempts) == 2
        statuses = {a.status for a in attempts}
        assert statuses == {"FAILED", "PAID"}

        db.refresh(order)
        assert order.payment_status == "PAID"
    finally:
        cleanup_user(user["email"])
        db.close()


# ===========================================================================
# 6. Cancellation & Payment Concurrency Tests
# ===========================================================================

def test_27_cancellation_race_paid_order_cannot_be_cancelled(client):
    """Paid orders cannot be cancelled via cancel_order endpoint."""
    user = create_test_user(client, "pay_canc_race")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"])
        order.payment_status = "PAID"
        db.commit()

        cancel_resp = client.post(
            f"/orders/{order.id}/cancel",
            headers=user["headers"],
        )
        assert cancel_resp.status_code == 400
        assert "cannot cancel paid order" in cancel_resp.json()["detail"].lower()
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_28_cancellation_race_cancelled_order_payment_becomes_refund_required(mock_rzp, client):
    """Payment arriving after order is cancelled transitions to REFUND_REQUIRED without reactivating order."""
    user = create_test_user(client, "pay_canc_race2")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1800.00"))
        # Customer cancels order before payment finishes
        order.order_status = "CANCELLED"
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_canc_race",
            amount=Decimal("1800.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        rzp_payment_id = "pay_rzp_canc_race_1"
        valid_sig = make_valid_signature("order_rzp_canc_race", rzp_payment_id)

        mock_client = MagicMock()
        mock_client.payment.fetch.return_value = {
            "id": rzp_payment_id,
            "order_id": "order_rzp_canc_race",
            "amount": 180000,
            "currency": "INR",
            "status": "captured",
        }
        mock_rzp.return_value = mock_client

        resp = client.post(
            "/payments/verify",
            headers=user["headers"],
            json={
                "razorpay_order_id": "order_rzp_canc_race",
                "razorpay_payment_id": rzp_payment_id,
                "razorpay_signature": valid_sig,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["payment_status"] == "REFUND_REQUIRED"

        db.refresh(order)
        db.refresh(attempt)
        # Order is NOT reactivated
        assert order.order_status == "CANCELLED"
        assert order.payment_status == "REFUND_REQUIRED"
        assert attempt.status == "REFUND_REQUIRED"
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_KEY_ID", TEST_KEY_ID)
@patch("app.services.payment_service.RAZORPAY_KEY_SECRET", TEST_KEY_SECRET)
@patch("app.services.payment_service._get_razorpay_client")
def test_29_concurrent_payment_creation_is_race_safe(mock_rzp, client):
    """
    Two threads simultaneously request payment creation for the SAME order.
    PostgreSQL row-locking (with_for_update) guarantees:
    - Only 1 Razorpay order is created.
    - Exactly 1 PaymentAttempt row is persisted.
    - Both threads return identical gateway order IDs.
    """
    user = create_test_user(client, "pay_race_c")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("3500.00"))

        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            "id": "order_rzp_race_safe_999",
            "amount": 350000,
            "currency": "INR",
            "receipt": order.order_number,
        }
        mock_rzp.return_value = mock_client

        responses = []

        def call_create():
            local_client = TestClient(app)
            r = local_client.post(
                "/payments/create-order",
                headers=user["headers"],
                json={"order_id": str(order.id)},
            )
            responses.append(r)

        t1 = threading.Thread(target=call_create)
        t2 = threading.Thread(target=call_create)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(responses) == 2
        for r in responses:
            assert r.status_code == 200

        rzp_ids = [r.json()["razorpay_order_id"] for r in responses]
        assert rzp_ids[0] == rzp_ids[1]

        attempts = db.query(PaymentAttempt).filter(PaymentAttempt.order_id == order.id).all()
        assert len(attempts) == 1
    finally:
        cleanup_user(user["email"])
        db.close()


@patch("app.services.payment_service.RAZORPAY_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
def test_30_concurrent_duplicate_webhook_delivery(client):
    """
    Two threads simultaneously deliver identical webhook payload with the SAME event_id.
    PostgreSQL unique constraint and row locks guarantee:
    - Exactly 1 webhook event row is created.
    - Both threads return 200 OK without crashing.
    """
    user = create_test_user(client, "pay_wh_race")
    db = get_db_session()
    try:
        order = create_helper_order(db, user["uuid"], total=Decimal("1500.00"))
        attempt = PaymentAttempt(
            order_id=order.id,
            razorpay_order_id="order_rzp_wh_race",
            amount=Decimal("1500.00"),
            currency="INR",
            status="PENDING",
            provider="razorpay",
        )
        db.add(attempt)
        db.commit()

        event_id = f"evt_race_{uuid.uuid4().hex}"
        webhook_payload = {
            "id": event_id,
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_rzp_wh_race_1",
                        "order_id": "order_rzp_wh_race",
                        "amount": 150000,
                        "currency": "INR",
                    }
                }
            },
        }
        body_bytes = json.dumps(webhook_payload).encode("utf-8")
        sig = make_webhook_signature(body_bytes)

        headers = {
            "Content-Type": "application/json",
            "X-Razorpay-Signature": sig,
            "X-Razorpay-Event-Id": event_id,
        }

        responses = []

        def call_webhook():
            local_client = TestClient(app)
            r = local_client.post("/payments/webhook", data=body_bytes, headers=headers)
            responses.append(r)

        t1 = threading.Thread(target=call_webhook)
        t2 = threading.Thread(target=call_webhook)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(responses) == 2
        for r in responses:
            assert r.status_code == 200

        # Exactly 1 row in DB
        events = db.query(PaymentWebhookEvent).filter(PaymentWebhookEvent.event_id == event_id).all()
        assert len(events) == 1
        assert events[0].processed is True

        db.refresh(order)
        db.refresh(attempt)
        assert order.payment_status == "PAID"
        assert attempt.status == "PAID"
    finally:
        cleanup_user(user["email"])
        db.close()

