import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.product import Product, ProductSize
from app.services.user_service import UserServices


@pytest.fixture
def client():
    return TestClient(app)


def create_test_authenticated_user(client, prefix: str):
    """Helper to create, register, and authenticate a unique test user."""
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    password = f"TestPass!_{suffix}"
    
    reg_resp = client.post(
        "/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Cart",
            "last_name": "Tester"
        }
    )
    assert reg_resp.status_code == 201
    user_info = reg_resp.json()
    user_uuid = user_info.get("uuid") or user_info.get("id")

    login_resp = client.post(
        "/token",
        data={"username": email, "password": password}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    
    return {
        "email": email,
        "uuid": user_uuid,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"}
    }


def cleanup_user(email: str):
    """Teardown helper to remove a user and any cascaded carts."""
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user:
            cart = db.query(Cart).filter(Cart.user_id == user.uuid).first()
            if cart:
                db.delete(cart)
            db.delete(user)
            db.commit()
    finally:
        db.close()


@pytest.fixture
def user_a(client):
    user = create_test_authenticated_user(client, "user_a")
    yield user
    cleanup_user(user["email"])


@pytest.fixture
def user_b(client):
    user = create_test_authenticated_user(client, "user_b")
    yield user
    cleanup_user(user["email"])


@pytest.fixture
def sample_product():
    """Retrieve an existing product and one of its sizes from PostgreSQL."""
    db: Session = get_db_session()
    try:
        product = db.query(Product).filter(Product.sizes.any()).first()
        assert product is not None, "At least one product with sizes must exist in test database"
        size = product.sizes[0]
        return {
            "product_id": product.id,
            "product_slug": product.slug,
            "product_name": product.product_name,
            "price": product.price,
            "sale_price": product.sale_price,
            "effective_price": product.sale_price if product.sale_price is not None else product.price,
            "size_id": size.size_id,
            "size_label": size.size,
            "stock_quantity": size.stock_quantity
        }
    finally:
        db.close()


# ============================================================================
# 1. Cart Retrieval Tests
# ============================================================================

def test_get_cart_empty_initial(client, user_a):
    """Verify that an initial empty cart is returned with zero totals."""
    response = client.get("/cart", headers=user_a["headers"])
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total_items"] == 0
    assert data["subtotal"] == 0.0
    assert data["total"] == 0.0
    assert data["user_id"] == str(user_a["uuid"])


def test_get_cart_does_not_create_duplicate_carts(client, user_a):
    """Verify that calling GET /cart multiple times reuses the same cart ID."""
    resp1 = client.get("/cart", headers=user_a["headers"])
    resp2 = client.get("/cart", headers=user_a["headers"])
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert resp1.json()["id"] == resp2.json()["id"]


# ============================================================================
# 2. Add Item Tests
# ============================================================================

def test_add_item_success(client, user_a, sample_product):
    """Verify successfully adding an available product variant to the cart."""
    payload = {
        "product_id": sample_product["product_id"],
        "product_size_id": sample_product["size_id"],
        "quantity": 2
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 201
    data = response.json()
    assert len(data["items"]) == 1
    item = data["items"][0]
    assert item["product_id"] == sample_product["product_id"]
    assert item["quantity"] == 2
    assert item["price"] == sample_product["effective_price"]
    expected_subtotal = round(sample_product["effective_price"] * 2, 2)
    assert item["subtotal"] == expected_subtotal
    assert data["subtotal"] == expected_subtotal
    assert item["product"] is not None
    assert item["product"]["id"] == sample_product["product_id"]


def test_add_item_by_size_string(client, user_a, sample_product):
    """Verify adding an item using the size string label instead of ID."""
    payload = {
        "product_id": sample_product["product_id"],
        "size": sample_product["size_label"],
        "quantity": 1
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 201
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["size"] == sample_product["size_label"]


def test_add_same_item_increments_quantity(client, user_a, sample_product):
    """Verify that adding an identical product/variant increments quantity instead of adding a row."""
    payload = {
        "product_id": sample_product["product_id"],
        "product_size_id": sample_product["size_id"],
        "quantity": 1
    }
    resp1 = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert resp1.status_code == 201

    resp2 = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert resp2.status_code == 201
    data = resp2.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == 2
    assert data["total_items"] == 2


def test_add_item_nonexistent_product_returns_404(client, user_a):
    """Verify adding a non-existent product ID returns 404."""
    payload = {
        "product_id": 999999,
        "quantity": 1
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_add_item_invalid_size_returns_404_or_400(client, user_a, sample_product):
    """Verify that an invalid size string returns 404."""
    payload = {
        "product_id": sample_product["product_id"],
        "size": "NON_EXISTENT_SIZE_XYZ",
        "quantity": 1
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_add_item_invalid_quantity_rejected(client, user_a, sample_product):
    """Verify zero and negative quantities are rejected."""
    # Zero quantity
    resp_zero = client.post(
        "/cart/items",
        json={"product_id": sample_product["product_id"], "quantity": 0},
        headers=user_a["headers"]
    )
    assert resp_zero.status_code in (400, 422)

    # Negative quantity
    resp_neg = client.post(
        "/cart/items",
        json={"product_id": sample_product["product_id"], "quantity": -3},
        headers=user_a["headers"]
    )
    assert resp_neg.status_code in (400, 422)


def test_add_item_exceeding_stock_rejected(client, user_a, sample_product):
    """Verify requesting more items than available stock is rejected with HTTP 400."""
    available_stock = sample_product["stock_quantity"]
    payload = {
        "product_id": sample_product["product_id"],
        "product_size_id": sample_product["size_id"],
        "quantity": available_stock + 100
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 400
    assert "insufficient stock" in response.json()["detail"].lower()


def test_client_cannot_override_price(client, user_a, sample_product):
    """Verify that any client-supplied price is ignored; database price is used."""
    payload = {
        "product_id": sample_product["product_id"],
        "product_size_id": sample_product["size_id"],
        "quantity": 1,
        "price": 0.01  # Attempted override
    }
    response = client.post("/cart/items", json=payload, headers=user_a["headers"])
    assert response.status_code == 201
    item = response.json()["items"][0]
    assert item["price"] == sample_product["effective_price"]
    assert item["price"] != 0.01


# ============================================================================
# 3. Update Item Tests
# ============================================================================

def test_update_item_quantity_success(client, user_a, sample_product):
    """Verify successfully updating the quantity of a cart item."""
    add_resp = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    item_id = add_resp.json()["items"][0]["id"]

    update_resp = client.patch(
        f"/cart/items/{item_id}",
        json={"quantity": 3},
        headers=user_a["headers"]
    )
    assert update_resp.status_code == 200
    data = update_resp.json()
    assert data["items"][0]["quantity"] == 3
    assert data["items"][0]["subtotal"] == round(sample_product["effective_price"] * 3, 2)


def test_update_item_invalid_quantity_rejected(client, user_a, sample_product):
    """Verify updating to zero or negative quantity is rejected."""
    add_resp = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    item_id = add_resp.json()["items"][0]["id"]

    resp_zero = client.patch(
        f"/cart/items/{item_id}",
        json={"quantity": 0},
        headers=user_a["headers"]
    )
    assert resp_zero.status_code in (400, 422)


def test_update_item_exceeding_stock_rejected(client, user_a, sample_product):
    """Verify updating to quantity beyond available stock returns 400."""
    add_resp = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    item_id = add_resp.json()["items"][0]["id"]
    over_stock = sample_product["stock_quantity"] + 50

    response = client.patch(
        f"/cart/items/{item_id}",
        json={"quantity": over_stock},
        headers=user_a["headers"]
    )
    assert response.status_code == 400
    assert "insufficient stock" in response.json()["detail"].lower()


def test_cannot_update_another_users_cart_item(client, user_a, user_b, sample_product):
    """Verify that User A cannot update User B's cart item (returns HTTP 404)."""
    # User B adds an item
    b_add = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_b["headers"]
    )
    b_item_id = b_add.json()["items"][0]["id"]

    # User A attempts to update User B's item
    a_update = client.patch(
        f"/cart/items/{b_item_id}",
        json={"quantity": 5},
        headers=user_a["headers"]
    )
    assert a_update.status_code == 404
    assert "not found" in a_update.json()["detail"].lower()

    # Verify User B's item is unchanged
    b_cart = client.get("/cart", headers=user_b["headers"]).json()
    assert b_cart["items"][0]["quantity"] == 1


# ============================================================================
# 4. Remove and Clear Tests
# ============================================================================

def test_remove_cart_item_success(client, user_a, sample_product):
    """Verify removing a specific item from the cart."""
    add_resp = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 2
        },
        headers=user_a["headers"]
    )
    item_id = add_resp.json()["items"][0]["id"]

    del_resp = client.delete(f"/cart/items/{item_id}", headers=user_a["headers"])
    assert del_resp.status_code == 200
    assert len(del_resp.json()["items"]) == 0
    assert del_resp.json()["subtotal"] == 0.0


def test_cannot_remove_another_users_cart_item(client, user_a, user_b, sample_product):
    """Verify User A cannot delete User B's cart item (returns HTTP 404)."""
    b_add = client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 2
        },
        headers=user_b["headers"]
    )
    b_item_id = b_add.json()["items"][0]["id"]

    # User A tries to delete it
    a_del = client.delete(f"/cart/items/{b_item_id}", headers=user_a["headers"])
    assert a_del.status_code == 404

    # User B's cart still has the item
    b_cart = client.get("/cart", headers=user_b["headers"]).json()
    assert len(b_cart["items"]) == 1


def test_clear_cart_success(client, user_a, sample_product):
    """Verify clearing all items from the authenticated user's cart."""
    client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    clear_resp = client.delete("/cart", headers=user_a["headers"])
    assert clear_resp.status_code == 200
    data = clear_resp.json()
    assert len(data["items"]) == 0
    assert data["total_items"] == 0


def test_clear_cart_isolation_between_users(client, user_a, user_b, sample_product):
    """Verify clearing User A's cart does not affect User B's cart."""
    # Both add items
    client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    client.post(
        "/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 2
        },
        headers=user_b["headers"]
    )

    # User A clears cart
    client.delete("/cart", headers=user_a["headers"])

    # User B's cart still intact
    b_cart = client.get("/cart", headers=user_b["headers"]).json()
    assert len(b_cart["items"]) == 1
    assert b_cart["items"][0]["quantity"] == 2


# ============================================================================
# 5. Authentication and Security Isolation Tests
# ============================================================================

def test_cart_endpoints_require_authentication(client):
    """Verify unauthenticated requests return HTTP 401."""
    assert client.get("/cart").status_code == 401
    assert client.post("/cart/items", json={"product_id": 5, "quantity": 1}).status_code == 401
    assert client.patch("/cart/items/1", json={"quantity": 2}).status_code == 401
    assert client.delete("/cart/items/1").status_code == 401
    assert client.delete("/cart").status_code == 401


def test_api_prefix_cart_routes_work_identically(client, user_a, sample_product):
    """Verify routes mounted at /api/cart/ also function identically."""
    add_resp = client.post(
        "/api/cart/items",
        json={
            "product_id": sample_product["product_id"],
            "product_size_id": sample_product["size_id"],
            "quantity": 1
        },
        headers=user_a["headers"]
    )
    assert add_resp.status_code == 201

    get_resp = client.get("/api/cart", headers=user_a["headers"])
    assert get_resp.status_code == 200
    assert len(get_resp.json()["items"]) >= 1
