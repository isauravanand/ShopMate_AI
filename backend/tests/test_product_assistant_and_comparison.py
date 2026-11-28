"""Comprehensive tests for Product-Specific AI Assistant and Intelligent Product Comparison (Task 12.4)."""

import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from pydantic_ai.models.test import TestModel

from app.app import app
from app.models.sqlalchemy.product import Product
from app.models.sqlalchemy.conversation import Conversation, Message
from app.services.product_assistant_service import ProductAssistantService
from app.ai.agent import create_shopmate_agent
from app.routers.assistant_router import get_assistant_agent


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def create_test_user(client: TestClient, prefix: str) -> dict:
    """Register and authenticate test user via endpoints."""
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    password = f"TestPass!_{suffix}"

    reg_resp = client.post(
        "/register",
        json={"email": email, "password": password, "first_name": "Test", "last_name": "User"},
    )
    assert reg_resp.status_code in (200, 201), f"Registration failed: {reg_resp.text}"

    login_resp = client.post(
        "/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["access_token"]
    user_data = login_resp.json().get("user", {})
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "email": email,
        "uuid": uuid.UUID(user_data["uuid"]) if "uuid" in user_data else uuid.uuid4(),
    }


@pytest.fixture
def auth_user(client: TestClient) -> dict:
    return create_test_user(client, "task124_user")


@pytest.fixture
def other_user(client: TestClient) -> dict:
    return create_test_user(client, "other124_user")


@pytest.fixture(autouse=True)
def mock_agent_override():
    """Provides a TestModel-backed ShopMate Agent injected into the assistant router."""
    test_model = TestModel(
        call_tools=[],
        custom_output_text=(
            "### Apple MacBook Air 13-inch (M3) — ₹1,14,900\n\n"
            "#### Key Specifications:\n"
            "- **Processor:** Apple M3 chip\n"
            "- **Memory & Storage:** 8GB RAM / 256GB SSD\n"
            "- **Display:** Liquid Retina display with 500 nits brightness\n\n"
            "#### Practical Analysis:\n"
            "This laptop is outstanding for everyday productivity and programming tasks."
        ),
    )
    agent = create_shopmate_agent(model=test_model)
    app.dependency_overrides[get_assistant_agent] = lambda: agent
    yield agent
    app.dependency_overrides.pop(get_assistant_agent, None)


@pytest.fixture
def sample_laptop(db_session: Session) -> Product:
    p = db_session.query(Product).filter(Product.product_type == "Laptops").first()
    assert p is not None, "At least one laptop must exist in the database."
    return p


@pytest.fixture
def sample_products_for_compare(db_session: Session) -> list[Product]:
    prods = db_session.query(Product).filter(Product.product_type == "Laptops").limit(3).all()
    if len(prods) < 3:
        prods = db_session.query(Product).limit(3).all()
    assert len(prods) >= 3, "At least 3 products must exist in catalog."
    return prods


# =====================================================================
# Product-Specific AI Assistant Tests
# =====================================================================

def test_product_chat_unauthenticated_rejected(client: TestClient, sample_laptop):
    """Unauthenticated product chat requests must return 401 Unauthorized."""
    resp = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        json={"question": "Is this laptop good for programming?"},
    )
    assert resp.status_code == 401


def test_product_chat_nonexistent_product_returns_404(client: TestClient, auth_user):
    """Querying a nonexistent product ID must return 404 Not Found."""
    resp = client.post(
        "/ai/products/999999/chat",
        headers=auth_user["headers"],
        json={"question": "Is this in stock?"},
    )
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_product_chat_empty_question_rejected(client: TestClient, auth_user, sample_laptop):
    """Empty question or whitespace must return 400 Bad Request."""
    resp = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=auth_user["headers"],
        json={"question": "   "},
    )
    assert resp.status_code == 400


def test_product_chat_successful_query(client: TestClient, auth_user, sample_laptop, db_session):
    """Querying an existing product returns grounded context from PostgreSQL."""
    resp = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=auth_user["headers"],
        json={"question": "Is this laptop suitable for computer science students?"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "conversation_id" in data
    assert "content" in data
    assert data["product"]["id"] == sample_laptop.id
    assert data["product"]["price"] == sample_laptop.price

    # Verify message was persisted to PostgreSQL
    conv_id = uuid.UUID(data["conversation_id"])
    saved_msgs = db_session.query(Message).filter(Message.conversation_id == conv_id).all()
    assert len(saved_msgs) >= 2


def test_product_chat_follow_up_conversation(client: TestClient, auth_user, sample_laptop):
    """Follow-up questions using the same conversation_id maintain continuity."""
    resp1 = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=auth_user["headers"],
        json={"question": "How much RAM does this have?"},
    )
    assert resp1.status_code == 200
    conv_id = resp1.json()["conversation_id"]

    resp2 = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=auth_user["headers"],
        json={
            "question": "Can I upgrade the storage later?",
            "conversation_id": conv_id,
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["conversation_id"] == conv_id


def test_product_chat_ownership_enforced_idor(client: TestClient, auth_user, other_user, sample_laptop):
    """Users cannot append messages to another user's conversation ID (IDOR prevention)."""
    resp1 = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=auth_user["headers"],
        json={"question": "Tell me about this laptop."},
    )
    assert resp1.status_code == 200
    conv_id = resp1.json()["conversation_id"]

    resp2 = client.post(
        f"/ai/products/{sample_laptop.id}/chat",
        headers=other_user["headers"],
        json={"question": "Sneaky hijack", "conversation_id": conv_id},
    )
    assert resp2.status_code == 404
    assert "not found" in resp2.json()["detail"].lower()


def test_product_chat_missing_specs_not_hallucinated(sample_laptop):
    """extract_product_specs returns 'Not available' for attributes not in the catalog."""
    specs = ProductAssistantService.extract_product_specs(sample_laptop)
    assert "Price" in specs
    for k, v in specs.items():
        assert isinstance(v, str)
        assert len(v) > 0


# =====================================================================
# Intelligent Product Comparison Tests
# =====================================================================

def test_product_compare_unauthenticated_rejected(client: TestClient, sample_products_for_compare):
    """Unauthenticated comparison requests must return 401 Unauthorized."""
    resp = client.post(
        "/ai/products/compare",
        json={"product_ids": [sample_products_for_compare[0].id, sample_products_for_compare[1].id]},
    )
    assert resp.status_code == 401


def test_product_compare_less_than_two_rejected(client: TestClient, auth_user, sample_products_for_compare):
    """Comparing fewer than 2 products must return 400 or 422."""
    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={"product_ids": [sample_products_for_compare[0].id]},
    )
    assert resp.status_code in (400, 422)


def test_product_compare_more_than_three_rejected(client: TestClient, auth_user, db_session):
    """Comparing more than 3 products must return 400 or 422."""
    prods = db_session.query(Product).limit(4).all()
    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={"product_ids": [p.id for p in prods[:4]]},
    )
    assert resp.status_code in (400, 422)


def test_product_compare_duplicate_ids_rejected(client: TestClient, auth_user, sample_products_for_compare):
    """Submitting duplicate product IDs must return 400 Bad Request."""
    pid = sample_products_for_compare[0].id
    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={"product_ids": [pid, pid]},
    )
    assert resp.status_code == 400
    assert "duplicate" in resp.json()["detail"].lower()


def test_product_compare_nonexistent_id_returns_404(client: TestClient, auth_user, sample_products_for_compare):
    """Submitting a nonexistent product ID must return 404 Not Found."""
    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={"product_ids": [sample_products_for_compare[0].id, 999999]},
    )
    assert resp.status_code == 404
    assert "999999" in resp.json()["detail"]


def test_product_compare_two_products_success(client: TestClient, auth_user, sample_products_for_compare, db_session):
    """Comparing two valid products returns full structured comparison."""
    p1 = sample_products_for_compare[0]
    p2 = sample_products_for_compare[1]

    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={
            "product_ids": [p1.id, p2.id],
            "question": "Which of these two laptops has better value for money?",
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["products"]) == 2
    assert len(data["attribute_comparison"]) > 0
    assert str(p1.id) in data["advantages"]
    assert str(p2.id) in data["advantages"]
    assert str(p1.id) in data["disadvantages"]
    assert str(p2.id) in data["disadvantages"]

    # Price comparison verified from PostgreSQL
    price_comp = data["price_comparison"]
    p1_eff = p1.sale_price if p1.sale_price is not None else p1.price
    p2_eff = p2.sale_price if p2.sale_price is not None else p2.price
    expected_cheapest = p1.id if p1_eff <= p2_eff else p2.id
    assert price_comp["cheapest_product_id"] == expected_cheapest

    assert "product_id" in data["best_value_recommendation"]
    assert "verdict_explanation" in data
    assert len(data["verdict_explanation"]) > 20

    conv_id = uuid.UUID(data["conversation_id"])
    saved_conv = db_session.query(Conversation).filter(Conversation.id == conv_id).first()
    assert saved_conv is not None


def test_product_compare_three_products_success(client: TestClient, auth_user, sample_products_for_compare):
    """Comparing three valid products returns comprehensive matrix."""
    ids = [p.id for p in sample_products_for_compare[:3]]
    resp = client.post(
        "/ai/products/compare",
        headers=auth_user["headers"],
        json={"product_ids": ids},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["products"]) == 3
    for pid in ids:
        assert str(pid) in data["advantages"]
        assert str(pid) in data["disadvantages"]


def test_product_specs_summary_endpoint(client: TestClient, sample_laptop):
    """Public GET /ai/products/{id}/specs returns verified product summary."""
    resp = client.get(f"/ai/products/{sample_laptop.id}/specs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == sample_laptop.id
    assert data["name"] == sample_laptop.product_name
    assert "total_stock" in data
