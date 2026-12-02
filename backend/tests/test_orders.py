import uuid
import threading
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.order import Order, OrderItem, ShippingAddress
from app.models.sqlalchemy.product import Product, ProductSize
from app.services.order_service import OrderService


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def cleanup_test_products():
    """Ensure any temporary test products are cleaned up after every test run."""
    yield
    db = get_db_session()
    try:
        prods = db.query(Product).filter(Product.slug.like('test-order-product-%')).all()
        for p in prods:
            db.query(Cart_Item).filter(Cart_Item.product_id == p.id).delete(synchronize_session=False)
            db.query(OrderItem).filter(OrderItem.product_id == p.id).delete(synchronize_session=False)
            db.query(ProductSize).filter(ProductSize.product_id == p.id).delete(synchronize_session=False)
            db.delete(p)
        db.commit()
    finally:
        db.close()


def create_test_user(client, prefix: str = "order_user"):
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    password = f"OrderPass!_{suffix}"

    reg = client.post(
        "/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Order",
            "last_name": "Tester"
        }
    )
    assert reg.status_code == 201
    user_data = reg.json()
    user_uuid = user_data.get("uuid") or user_data.get("id")

    login = client.post(
        "/token",
        data={"username": email, "password": password}
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    return {
        "email": email,
        "uuid": user_uuid,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"}
    }


def cleanup_user(email: str):
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user:
            db.query(Cart_Item).filter(Cart_Item.cart.has(user_id=user.uuid)).delete(synchronize_session=False)
            db.query(Cart).filter(Cart.user_id == user.uuid).delete(synchronize_session=False)
            db.query(OrderItem).filter(OrderItem.order.has(user_id=user.uuid)).delete(synchronize_session=False)
            db.query(Order).filter(Order.user_id == user.uuid).delete(synchronize_session=False)
            db.query(ShippingAddress).filter(ShippingAddress.user_id == user.uuid).delete(synchronize_session=False)
            db.delete(user)
            db.commit()
    finally:
        db.close()


def create_test_product(db: Session, price: float = 1200.0, stock: int = 10, sale_price: float = None):
    suffix = uuid.uuid4().hex[:6]
    product = Product(
        slug=f"test-order-product-{suffix}",
        product_name=f"Test Order Product {suffix}",
        product_type="Electronics",
        price=price,
        sale_price=sale_price,
        blurb="Test product for orders",
        description="Detailed description for testing orders",
        image_url="https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=300"
    )
    db.add(product)
    db.flush()

    size = ProductSize(
        product_id=product.id,
        size="Standard",
        stock_quantity=stock
    )
    db.add(size)
    db.commit()
    db.refresh(product)
    db.refresh(size)
    return product, size


def test_1_successful_order_creation_and_cart_cleared(client):
    """PostgreSQL Test: Validates successful order placement, stock decrement, and cart clearing."""
    user = create_test_user(client, "test_success")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1500.0, stock=5)

        # Add item to cart
        add_resp = client.post(
            "/cart/items",
            headers=user["headers"],
            json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2}
        )
        assert add_resp.status_code == 201

        # Preview checkout
        preview_resp = client.post("/orders/checkout/preview", headers=user["headers"])
        assert preview_resp.status_code == 200
        preview = preview_resp.json()
        assert preview["total_items"] == 2
        assert Decimal(str(preview["subtotal"])) == Decimal('3000.00')
        assert Decimal(str(preview["shipping_charge"])) == Decimal('0.00')  # Free shipping over threshold

        # Place order with valid mandatory idempotency key
        order_payload = {
            "idempotency_key": f"key_{uuid.uuid4().hex}",
            "shipping_address": {
                "full_name": "Saurav Anand",
                "address_line1": "123 Tech Park",
                "address_line2": "Suite 4B",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560001",
                "country": "India",
                "phone": "+919876543210",
                "save_address": True
            }
        }
        order_resp = client.post("/orders", headers=user["headers"], json=order_payload)
        assert order_resp.status_code == 201
        order = order_resp.json()

        assert order["order_number"].startswith("ORD-")
        assert order["order_status"] == "PENDING"
        assert order["payment_status"] == "PENDING"
        assert len(order["items"]) == 1
        assert order["items"][0]["quantity"] == 2
        assert Decimal(str(order["items"][0]["unit_price"])) == Decimal('1500.00')
        assert Decimal(str(order["items"][0]["line_total"])) == Decimal('3000.00')

        # Verify inventory decremented: 5 - 2 = 3
        db.refresh(size)
        assert size.stock_quantity == 3

        # Verify cart was cleared after successful order
        cart_resp = client.get("/cart", headers=user["headers"])
        assert cart_resp.status_code == 200
        assert len(cart_resp.json()["items"]) == 0
    finally:
        cleanup_user(user["email"])
        db.close()


def test_2_unauthenticated_order_creation(client):
    """PostgreSQL Test: Enforces JWT authentication requirements."""
    resp = client.post(
        "/orders",
        json={"shipping_address": {"full_name": "Guest", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "123", "phone": "1234567890"}}
    )
    assert resp.status_code in [401, 403]


def test_3_accessing_another_users_order(client):
    """PostgreSQL Test: Enforces multi-tenant authorization boundaries."""
    user1 = create_test_user(client, "user_one")
    user2 = create_test_user(client, "user_two")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=800.0, stock=5)
        client.post("/cart/items", headers=user1["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        order_resp = client.post(
            "/orders",
            headers=user1["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "User 1", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "12345", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 201
        order_id = order_resp.json()["id"]

        # User 2 tries to access User 1's order
        get_resp = client.get(f"/orders/{order_id}", headers=user2["headers"])
        assert get_resp.status_code == 404
        assert "not found" in get_resp.json()["detail"].lower()
    finally:
        cleanup_user(user1["email"])
        cleanup_user(user2["email"])
        db.close()


def test_4_empty_cart_order_creation(client):
    """PostgreSQL Test: Rejects order creation when shopping cart is empty."""
    user = create_test_user(client, "empty_cart_user")
    try:
        resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "No Items", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "111222", "phone": "9999999999"}
            }
        )
        assert resp.status_code == 400
        assert "cart is empty" in resp.json()["detail"].lower()
    finally:
        cleanup_user(user["email"])


def test_5_insufficient_inventory_prevents_order(client):
    """PostgreSQL Test: Rejects order when inventory is insufficient."""
    user = create_test_user(client, "low_stock_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=500.0, stock=2)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2})

        # Another event reduces stock to 1 in DB
        size.stock_quantity = 1
        db.commit()

        # Checkout preview flags inventory issue
        preview = client.post("/orders/checkout/preview", headers=user["headers"]).json()
        assert preview["has_inventory_issues"] is True

        # Order creation fails
        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Stock Tester", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "111222", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 400
        assert "insufficient inventory" in order_resp.json()["detail"].lower()

        # Stock remains at 1
        db.refresh(size)
        assert size.stock_quantity == 1
    finally:
        cleanup_user(user["email"])
        db.close()


def test_6_invalid_product_variant(client):
    """PostgreSQL Test: Rejects cart additions of mismatched product variants."""
    user = create_test_user(client, "invalid_variant_user")
    db = get_db_session()
    try:
        product_a, size_a = create_test_product(db, price=600.0, stock=5)
        product_b, size_b = create_test_product(db, price=800.0, stock=5)

        add_resp = client.post(
            "/cart/items",
            headers=user["headers"],
            json={"product_id": product_a.id, "product_size_id": size_b.size_id, "quantity": 1}
        )
        assert add_resp.status_code in [400, 404]
    finally:
        cleanup_user(user["email"])
        db.close()


def test_7_price_changed_after_adding_to_cart(client):
    """PostgreSQL Test: Ensures server-authoritative catalog pricing is enforced."""
    user = create_test_user(client, "price_change_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1000.0, stock=5)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        # Change catalog price to 1400.0
        product.price = 1400.0
        db.commit()

        # Preview must detect price change
        preview_resp = client.post("/orders/checkout/preview", headers=user["headers"])
        assert preview_resp.status_code == 200
        preview = preview_resp.json()
        assert preview["has_price_changes"] is True
        assert Decimal(str(preview["items"][0]["cart_unit_price"])) == Decimal('1000.00')
        assert Decimal(str(preview["items"][0]["current_unit_price"])) == Decimal('1400.00')

        # Order creation must charge the verified catalog price (1400.0) not the stale cart price
        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Price Check", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "111222", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 201
        order = order_resp.json()
        assert Decimal(str(order["subtotal"])) == Decimal('1400.00')
        assert Decimal(str(order["items"][0]["unit_price"])) == Decimal('1400.00')
    finally:
        cleanup_user(user["email"])
        db.close()


def test_8_inventory_changed_after_adding_to_cart(client):
    """PostgreSQL Test: Rejects checkout when inventory depletes before checkout."""
    user = create_test_user(client, "stock_change_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=750.0, stock=3)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 3})

        # Decrease stock to 0
        size.stock_quantity = 0
        db.commit()

        preview_resp = client.post("/orders/checkout/preview", headers=user["headers"])
        assert preview_resp.status_code == 200
        assert preview_resp.json()["has_inventory_issues"] is True

        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Zero Stock", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "111222", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 400
    finally:
        cleanup_user(user["email"])
        db.close()


def test_9_idempotency_prevents_duplicate_orders(client):
    """PostgreSQL Test: Guarantees duplicate submissions with same key return identical order."""
    user = create_test_user(client, "idempotency_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=2000.0, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        idempotency_key = f"key_{uuid.uuid4().hex}"
        payload = {
            "idempotency_key": idempotency_key,
            "shipping_address": {"full_name": "Idempotent User", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
        }

        # Request 1
        resp1 = client.post("/orders", headers=user["headers"], json=payload)
        assert resp1.status_code == 201
        order1 = resp1.json()

        # Request 2 with same idempotency key
        resp2 = client.post("/orders", headers=user["headers"], json=payload)
        assert resp2.status_code in [200, 201]
        order2 = resp2.json()

        # Must return the identical order without charging stock again!
        assert order1["id"] == order2["id"]
        assert order1["order_number"] == order2["order_number"]

        db.refresh(size)
        assert size.stock_quantity == 9  # Only deducted once!
    finally:
        cleanup_user(user["email"])
        db.close()


def test_10_concurrent_checkout_attempts_prevent_overselling(client):
    """PostgreSQL Concurrency Test: Two users race to buy the final stock unit."""
    db = get_db_session()
    user_a = create_test_user(client, "concurrent_a")
    user_b = create_test_user(client, "concurrent_b")

    try:
        # Stock = 1, both users want 1
        product, size = create_test_product(db, price=5000.0, stock=1)
        client.post("/cart/items", headers=user_a["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})
        client.post("/cart/items", headers=user_b["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        results = []

        def place_order(user_info, key):
            client_local = TestClient(app)
            r = client_local.post(
                "/orders",
                headers=user_info["headers"],
                json={
                    "idempotency_key": key,
                    "shipping_address": {"full_name": "Concurrent", "address_line1": "123 Main Street", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
                }
            )
            results.append(r.status_code)

        key_a = f"key_a_{uuid.uuid4().hex}"
        key_b = f"key_b_{uuid.uuid4().hex}"

        t1 = threading.Thread(target=place_order, args=(user_a, key_a))
        t2 = threading.Thread(target=place_order, args=(user_b, key_b))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly ONE succeeds (201) and ONE fails (400 insufficient inventory)
        assert 201 in results
        assert 400 in results

        db.refresh(size)
        assert size.stock_quantity == 0  # Not negative!
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


def test_11_database_rollback_on_failure(client):
    """PostgreSQL Test: Verifies complete transaction rollback upon error."""
    user = create_test_user(client, "rollback_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1100.0, stock=5)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2})

        # Submit without shipping address
        resp = client.post(
            "/orders",
            headers=user["headers"],
            json={"idempotency_key": f"key_{uuid.uuid4().hex}"}
        )
        assert resp.status_code == 400

        # Verify no orders created
        user_orders = db.query(Order).filter(Order.user_id == uuid.UUID(user["uuid"])).count()
        assert user_orders == 0

        # Stock unchanged
        db.refresh(size)
        assert size.stock_quantity == 5
    finally:
        cleanup_user(user["email"])
        db.close()


def test_12_correct_decimal_monetary_calculations(client):
    """
    PostgreSQL & Unit Test: Verifies financial calculation precision using Decimal and ROUND_HALF_UP.
    Tests default zero-tax demo mode, configurable tax rates, inclusive vs exclusive tax, and shipping thresholds.
    """
    user = create_test_user(client, "decimal_user")
    db = get_db_session()
    try:
        # Default demo configuration: 0 tax, shipping fee = 99 for subtotal < 999
        product, size = create_test_product(db, price=499.50, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        preview = client.post("/orders/checkout/preview", headers=user["headers"]).json()
        assert Decimal(str(preview["subtotal"])) == Decimal('499.50')
        assert Decimal(str(preview["shipping_charge"])) == Decimal('99.00')
        assert Decimal(str(preview["tax_amount"])) == Decimal('0.00')
        assert Decimal(str(preview["final_total"])) == Decimal('598.50')

        order = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Decimal Test", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        ).json()

        assert Decimal(str(order["subtotal"])) == Decimal('499.50')
        assert Decimal(str(order["shipping_charge"])) == Decimal('99.00')
        assert Decimal(str(order["tax_amount"])) == Decimal('0.00')
        assert Decimal(str(order["final_total"])) == Decimal('598.50')

        # Unit verification of calculate_financials with configurable tax (18% GST exclusive)
        fin_exclusive = OrderService.calculate_financials(
            subtotal=Decimal('499.50'),
            tax_rate=Decimal('0.18'),
            tax_inclusive=False,
            free_shipping_threshold=Decimal('999.00'),
            standard_shipping_fee=Decimal('99.00')
        )
        assert fin_exclusive["subtotal"] == Decimal('499.50')
        assert fin_exclusive["tax_amount"] == Decimal('89.91')  # 499.50 * 0.18 = 89.91
        assert fin_exclusive["shipping_charge"] == Decimal('99.00')
        assert fin_exclusive["final_total"] == Decimal('688.41')  # 499.50 + 99.00 + 89.91

        # Unit verification of calculate_financials with tax inclusive (tax included in catalog price)
        fin_inclusive = OrderService.calculate_financials(
            subtotal=Decimal('1180.00'),
            tax_rate=Decimal('0.18'),
            tax_inclusive=True,
            free_shipping_threshold=Decimal('999.00'),
            standard_shipping_fee=Decimal('99.00')
        )
        assert fin_inclusive["subtotal"] == Decimal('1180.00')
        assert fin_inclusive["shipping_charge"] == Decimal('0.00')  # Free shipping >= 999
        # 1180 - (1180 / 1.18) = 1180 - 1000 = 180.00 tax included
        assert fin_inclusive["tax_amount"] == Decimal('180.00')
        assert fin_inclusive["final_total"] == Decimal('1180.00')

        # Rounding check: test ROUND_HALF_UP precision
        fin_round = OrderService.calculate_financials(
            subtotal=Decimal('499.555'),
            tax_rate=Decimal('0.05'),
            tax_inclusive=False
        )
        assert fin_round["subtotal"] == Decimal('499.56')
        assert fin_round["tax_amount"] == Decimal('24.98')  # 499.56 * 0.05 = 24.978 -> 24.98
    finally:
        cleanup_user(user["email"])
        db.close()


def test_13_cart_cleared_only_after_successful_order(client):
    """PostgreSQL Test: Ensures cart is preserved on failure and cleared only on success."""
    user = create_test_user(client, "cart_clear_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1000.0, stock=1)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        # Failed attempt: stock reduced to 0 before checkout
        size.stock_quantity = 0
        db.commit()

        failed_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Fail Test", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        )
        assert failed_resp.status_code == 400

        # Cart still has the item!
        cart = client.get("/cart", headers=user["headers"]).json()
        assert len(cart["items"]) == 1

        # Now replenish stock and place successfully
        size.stock_quantity = 10
        db.commit()

        success_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Success Test", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        )
        assert success_resp.status_code == 201

        # Now cart is cleared
        cart_after = client.get("/cart", headers=user["headers"]).json()
        assert len(cart_after["items"]) == 0
    finally:
        cleanup_user(user["email"])
        db.close()


def test_14_order_history_pagination(client):
    """PostgreSQL Test: Validates order listing pagination parameters."""
    user = create_test_user(client, "pagination_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=200.0, stock=100)

        # Create 3 orders
        for i in range(3):
            client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})
            client.post(
                "/orders",
                headers=user["headers"],
                json={
                    "idempotency_key": f"key_{uuid.uuid4().hex}",
                    "shipping_address": {"full_name": f"User {i}", "address_line1": f"123 Street {i}", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
                }
            )

        # Page 1 with size 2
        p1 = client.get("/orders?page=1&size=2", headers=user["headers"]).json()
        assert p1["total"] == 3
        assert len(p1["items"]) == 2
        assert p1["pages"] == 2
        assert p1["page"] == 1

        # Page 2 with size 2
        p2 = client.get("/orders?page=2&size=2", headers=user["headers"]).json()
        assert len(p2["items"]) == 1
        assert p2["page"] == 2
    finally:
        cleanup_user(user["email"])
        db.close()


def test_15_order_detail_ownership_and_cancellation(client):
    """PostgreSQL Test: Validates order details query and basic cancellation workflow."""
    user = create_test_user(client, "cancel_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1200.0, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 3})

        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Cancel Test", "address_line1": "123 Main Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 201
        order = order_resp.json()
        order_num = order["order_number"]

        db.refresh(size)
        assert size.stock_quantity == 7

        # Fetch detail by order_number
        detail = client.get(f"/orders/{order_num}", headers=user["headers"]).json()
        assert detail["order_number"] == order_num
        assert detail["order_status"] == "PENDING"

        # Cancel order
        cancel_resp = client.post(f"/orders/{order_num}/cancel", headers=user["headers"])
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["order_status"] == "CANCELLED"

        # Inventory restored: 7 + 3 = 10
        db.refresh(size)
        assert size.stock_quantity == 10

        # Attempt to cancel again fails with 400
        re_cancel = client.post(f"/orders/{order_num}/cancel", headers=user["headers"])
        assert re_cancel.status_code == 400
        assert "already cancelled" in re_cancel.json()["detail"].lower()
    finally:
        cleanup_user(user["email"])
        db.close()


def test_16_mandatory_idempotency_key_validation(client):
    """
    PostgreSQL Test: Enforces mandatory idempotency key, length boundaries (8-64 chars),
    and character pattern constraints.
    """
    user = create_test_user(client, "key_valid_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=900.0, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        base_address = {"full_name": "Key Tester", "address_line1": "123 Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}

        # 1. Missing idempotency key entirely -> 400
        resp_missing = client.post("/orders", headers=user["headers"], json={"shipping_address": base_address})
        assert resp_missing.status_code == 400
        assert "idempotency key is required" in resp_missing.json()["detail"].lower()

        # 2. Key too short (< 8 chars) -> 400
        resp_short = client.post(
            "/orders",
            headers=user["headers"],
            json={"idempotency_key": "short", "shipping_address": base_address}
        )
        assert resp_short.status_code == 400
        assert "between 8 and 64 characters" in resp_short.json()["detail"].lower()

        # 3. Key too long (> 64 chars) -> rejected (422 by Pydantic schema or 400 by OrderService)
        resp_long = client.post(
            "/orders",
            headers=user["headers"],
            json={"idempotency_key": "a" * 65, "shipping_address": base_address}
        )
        assert resp_long.status_code in [400, 422]

        # 3b. Key too long via header -> 400 by OrderService
        resp_long_hdr = client.post(
            "/orders",
            headers={**user["headers"], "X-Idempotency-Key": "a" * 65},
            json={"shipping_address": base_address}
        )
        assert resp_long_hdr.status_code == 400
        assert "between 8 and 64 characters" in resp_long_hdr.json()["detail"].lower()

        # 4. Key with invalid characters (spaces / punctuation) -> 400
        resp_invalid_chars = client.post(
            "/orders",
            headers=user["headers"],
            json={"idempotency_key": "invalid key with spaces", "shipping_address": base_address}
        )
        assert resp_invalid_chars.status_code == 400
        assert "invalid characters" in resp_invalid_chars.json()["detail"].lower()

        # 5. Header delivery of valid key -> 201
        valid_key = f"hdr_key_{uuid.uuid4().hex}"
        resp_valid_header = client.post(
            "/orders",
            headers={**user["headers"], "X-Idempotency-Key": valid_key},
            json={"shipping_address": base_address}
        )
        assert resp_valid_header.status_code == 201
        assert resp_valid_header.json()["idempotency_key"] == valid_key
    finally:
        cleanup_user(user["email"])
        db.close()


def test_17_cross_user_idempotency_key_independence(client):
    """
    PostgreSQL Test: Confirms composite (user_id, idempotency_key) constraint allows
    two distinct users to independently submit identical idempotency keys without collision.
    """
    user_a = create_test_user(client, "cross_user_a")
    user_b = create_test_user(client, "cross_user_b")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=650.0, stock=20)
        client.post("/cart/items", headers=user_a["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})
        client.post("/cart/items", headers=user_b["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        shared_key = f"shared_order_key_{uuid.uuid4().hex[:16]}"
        addr = {"full_name": "Tester", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}

        # User A places order with shared_key
        resp_a = client.post("/orders", headers=user_a["headers"], json={"idempotency_key": shared_key, "shipping_address": addr})
        assert resp_a.status_code == 201
        order_a = resp_a.json()

        # User B places order with the EXACT SAME shared_key -> MUST NOT FAIL OR COLLIDE
        resp_b = client.post("/orders", headers=user_b["headers"], json={"idempotency_key": shared_key, "shipping_address": addr})
        assert resp_b.status_code == 201
        order_b = resp_b.json()

        assert order_a["id"] != order_b["id"]
        assert order_a["user_id"] != order_b["user_id"]
        assert order_a["idempotency_key"] == shared_key
        assert order_b["idempotency_key"] == shared_key

        db.refresh(size)
        assert size.stock_quantity == 18  # 20 - 1 - 1 = 18
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


def test_18_order_cancellation_state_and_payment_guards(client):
    """
    PostgreSQL Test: Verifies cancellation rejection for:
    - Paid orders (payment_status == 'PAID') without refund workflow
    - Shipped orders (order_status == 'SHIPPED')
    - Delivered orders (order_status == 'DELIVERED')
    - Disallowed status transitions
    """
    user = create_test_user(client, "guards_user")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1500.0, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Guard Test", "address_line1": "123 Road", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 201
        order_id = order_resp.json()["id"]

        # Case 1: Paid order cannot be cancelled
        order_row = db.query(Order).filter(Order.id == order_id).first()
        order_row.payment_status = "PAID"
        db.commit()

        cancel_paid = client.post(f"/orders/{order_id}/cancel", headers=user["headers"])
        assert cancel_paid.status_code == 400
        assert "paid" in cancel_paid.json()["detail"].lower()

        # Reset payment status
        order_row.payment_status = "PENDING"

        # Case 2: Shipped order cannot be cancelled
        order_row.order_status = "SHIPPED"
        db.commit()

        cancel_shipped = client.post(f"/orders/{order_id}/cancel", headers=user["headers"])
        assert cancel_shipped.status_code == 400
        assert "shipped" in cancel_shipped.json()["detail"].lower() or "dispatched" in cancel_shipped.json()["detail"].lower()

        # Case 3: Delivered order cannot be cancelled
        order_row.order_status = "DELIVERED"
        db.commit()

        cancel_delivered = client.post(f"/orders/{order_id}/cancel", headers=user["headers"])
        assert cancel_delivered.status_code == 400
        assert "delivered" in cancel_delivered.json()["detail"].lower() or "dispatched" in cancel_delivered.json()["detail"].lower()

        # Reset to PENDING and verify cancellation succeeds
        order_row.order_status = "PENDING"
        db.commit()

        cancel_valid = client.post(f"/orders/{order_id}/cancel", headers=user["headers"])
        assert cancel_valid.status_code == 200
        assert cancel_valid.json()["order_status"] == "CANCELLED"
    finally:
        cleanup_user(user["email"])
        db.close()


def test_19_postgresql_concurrency_simultaneous_idempotency_requests(client):
    """
    PostgreSQL Concurrency Test: Validates race-condition handling when two threads
    submit the SAME idempotency key for the SAME user simultaneously.
    PostgreSQL row-locking and composite unique constraint guarantee:
    - Exactly one physical row is inserted into PostgreSQL.
    - Both threads return the identical order.
    - Inventory is deducted exactly once.
    """
    user = create_test_user(client, "concurrent_idem")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=2500.0, stock=10)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2})

        shared_key = f"race_key_{uuid.uuid4().hex}"
        responses = []

        def submit_order():
            client_local = TestClient(app)
            r = client_local.post(
                "/orders",
                headers=user["headers"],
                json={
                    "idempotency_key": shared_key,
                    "shipping_address": {"full_name": "Racer", "address_line1": "Speed Way", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
                }
            )
            responses.append(r)

        t1 = threading.Thread(target=submit_order)
        t2 = threading.Thread(target=submit_order)

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Both calls must succeed (status 200 or 201)
        assert len(responses) == 2
        for r in responses:
            assert r.status_code in [200, 201]

        # Both responses must return the same order
        order_ids = [r.json()["id"] for r in responses]
        assert order_ids[0] == order_ids[1]

        # Verify in PostgreSQL: exactly 1 order row exists
        orders_in_db = db.query(Order).filter(Order.idempotency_key == shared_key).all()
        assert len(orders_in_db) == 1

        # Inventory was deducted strictly once: 10 - 2 = 8
        db.refresh(size)
        assert size.stock_quantity == 8
    finally:
        cleanup_user(user["email"])
        db.close()


def test_20_postgresql_concurrency_simultaneous_cancellation_requests(client):
    """
    PostgreSQL Concurrency Test: Validates that simultaneous cancellation requests
    using SELECT ... FOR UPDATE row-level locking cannot restore stock twice.
    """
    user = create_test_user(client, "concurrent_cancel")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=3000.0, stock=5)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2})

        order_resp = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {"full_name": "Cancel Racer", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
            }
        )
        assert order_resp.status_code == 201
        order_id = order_resp.json()["id"]

        db.refresh(size)
        assert size.stock_quantity == 3  # 5 - 2 = 3

        cancel_results = []

        def submit_cancel():
            client_local = TestClient(app)
            r = client_local.post(f"/orders/{order_id}/cancel", headers=user["headers"])
            cancel_results.append(r.status_code)

        t1 = threading.Thread(target=submit_cancel)
        t2 = threading.Thread(target=submit_cancel)

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly ONE thread gets 200 (cancelled), the other thread gets 400 (already cancelled)
        assert 200 in cancel_results
        assert 400 in cancel_results

        # Inventory restored strictly once: 3 + 2 = 5 (NEVER 7!)
        db.refresh(size)
        assert size.stock_quantity == 5
    finally:
        cleanup_user(user["email"])
        db.close()


def test_21_postgresql_concurrency_prevent_negative_inventory(client):
    """
    PostgreSQL Concurrency Test: Confirms that concurrent orders cannot reduce inventory
    below zero under heavy race conditions on the final inventory unit.
    """
    user_a = create_test_user(client, "neg_inv_a")
    user_b = create_test_user(client, "neg_inv_b")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=4500.0, stock=1)
        client.post("/cart/items", headers=user_a["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})
        client.post("/cart/items", headers=user_b["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 1})

        order_results = []

        def place_order_thread(user_obj, key):
            c = TestClient(app)
            res = c.post(
                "/orders",
                headers=user_obj["headers"],
                json={
                    "idempotency_key": key,
                    "shipping_address": {"full_name": "Customer", "address_line1": "Road 1", "city": "City", "state": "State", "postal_code": "560001", "phone": "9999999999"}
                }
            )
            order_results.append(res.status_code)

        t1 = threading.Thread(target=place_order_thread, args=(user_a, f"key_a_{uuid.uuid4().hex}"))
        t2 = threading.Thread(target=place_order_thread, args=(user_b, f"key_b_{uuid.uuid4().hex}"))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly one succeeds (201) and one is rejected (400)
        assert 201 in order_results
        assert 400 in order_results

        db.refresh(size)
        assert size.stock_quantity == 0
        assert size.stock_quantity >= 0  # Guarantees never negative
    finally:
        cleanup_user(user_a["email"])
        cleanup_user(user_b["email"])
        db.close()


def test_22_failed_transaction_leaves_no_stock_or_order_side_effects(client):
    """
    PostgreSQL Test: Verifies that an unhandled failure during order placement rolls back
    all database writes cleanly without orphan records or inventory deductions.
    """
    user = create_test_user(client, "rollback_atomic")
    db = get_db_session()
    try:
        product, size = create_test_product(db, price=1800.0, stock=5)
        client.post("/cart/items", headers=user["headers"], json={"product_id": product.id, "product_size_id": size.size_id, "quantity": 2})

        # Submit with invalid payload to trigger validation error
        res = client.post(
            "/orders",
            headers=user["headers"],
            json={
                "idempotency_key": f"key_{uuid.uuid4().hex}",
                "shipping_address": {
                    "full_name": "x",  # Too short, min 2 chars
                    "address_line1": "short",
                    "city": "",
                    "state": "",
                    "postal_code": "",
                    "phone": ""
                }
            }
        )
        assert res.status_code == 422

        # Verify no orders exist in DB
        db_orders = db.query(Order).filter(Order.user_id == uuid.UUID(user["uuid"])).all()
        assert len(db_orders) == 0

        # Verify stock was untouched
        db.refresh(size)
        assert size.stock_quantity == 5

        # Verify cart items remain untouched
        cart_resp = client.get("/cart", headers=user["headers"])
        assert len(cart_resp.json()["items"]) == 1
    finally:
        cleanup_user(user["email"])
        db.close()
