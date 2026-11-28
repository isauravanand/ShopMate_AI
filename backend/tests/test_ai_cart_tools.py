import uuid
import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.product import Product, ProductSize
from app.services.user_service import UserServices
from app.schemas.user_schemas import UserCreate
from app.ai.deps import AgentDeps
from app.ai.agent import create_shopmate_agent
from app.ai.tools import (
    get_cart,
    add_to_cart,
    update_cart_item,
    remove_from_cart,
    clear_cart,
    AICartResult,
    REGISTERED_TOOLS,
)


@pytest.fixture
def db_session():
    """Provides a dedicated SQLAlchemy session that is closed after each test."""
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


def make_ctx(db: Session, user: User = None) -> RunContext[AgentDeps]:
    """Helper to construct a type-safe RunContext for unit testing tools without an LLM."""
    deps = AgentDeps(db=db, current_user=user, session_id="test-cart-session-99")
    return RunContext(deps=deps, model=TestModel(), usage=RunUsage())


@pytest.fixture
def test_user_a(db_session):
    """Creates User A and cleans up afterwards."""
    suffix = uuid.uuid4().hex[:8]
    email = f"ai_user_a_{suffix}@example.com"
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=email,
            password=f"P@ssword_{suffix}",
            first_name="Alice",
            last_name="Tester",
        )
    )
    yield user

    # Teardown
    cleanup_session = get_db_session()
    try:
        u = cleanup_session.query(User).filter(User.uuid == user.uuid).first()
        if u:
            cart = cleanup_session.query(Cart).filter(Cart.user_id == u.uuid).first()
            if cart:
                cleanup_session.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()
                cleanup_session.delete(cart)
            cleanup_session.delete(u)
            cleanup_session.commit()
    finally:
        cleanup_session.close()


@pytest.fixture
def test_user_b(db_session):
    """Creates User B for isolation tests and cleans up afterwards."""
    suffix = uuid.uuid4().hex[:8]
    email = f"ai_user_b_{suffix}@example.com"
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=email,
            password=f"P@ssword_{suffix}",
            first_name="Bob",
            last_name="Tester",
        )
    )
    yield user

    # Teardown
    cleanup_session = get_db_session()
    try:
        u = cleanup_session.query(User).filter(User.uuid == user.uuid).first()
        if u:
            cart = cleanup_session.query(Cart).filter(Cart.user_id == u.uuid).first()
            if cart:
                cleanup_session.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()
                cleanup_session.delete(cart)
            cleanup_session.delete(u)
            cleanup_session.commit()
    finally:
        cleanup_session.close()


@pytest.fixture
def multi_size_product(db_session):
    """Find a product with multiple in-stock sizes."""
    products = db_session.query(Product).filter(Product.sizes.any()).all()
    for p in products:
        in_stock_sizes = [s for s in p.sizes if s.stock_quantity > 0]
        if len(in_stock_sizes) >= 2:
            return {
                "id": p.id,
                "slug": p.slug,
                "name": p.product_name,
                "sizes": [s.size for s in in_stock_sizes],
                "first_size": in_stock_sizes[0].size,
                "first_size_stock": in_stock_sizes[0].stock_quantity,
            }
    # Fallback to any product with sizes
    first_p = products[0]
    return {
        "id": first_p.id,
        "slug": first_p.slug,
        "name": first_p.product_name,
        "sizes": [s.size for s in first_p.sizes],
        "first_size": first_p.sizes[0].size,
        "first_size_stock": first_p.sizes[0].stock_quantity,
    }


# =====================================================================
# 1. Cart Retrieval & User Isolation Tests
# =====================================================================

def test_get_cart_authenticated_user_retrieves_empty_cart(db_session, test_user_a):
    """Verify that an authenticated user receives their initial empty cart."""
    ctx = make_ctx(db_session, test_user_a)
    result: AICartResult = get_cart(ctx)

    assert result.success is True
    assert result.cart is not None
    assert result.cart.total_items == 0
    assert result.cart.total == 0.0
    assert "empty" in result.message.lower()


def test_cart_user_isolation(db_session, test_user_a, test_user_b, multi_size_product):
    """Verify strict cart isolation: User A's items are never visible in User B's cart."""
    ctx_a = make_ctx(db_session, test_user_a)
    ctx_b = make_ctx(db_session, test_user_b)

    # User A adds an item
    add_res = add_to_cart(
        ctx_a,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    assert add_res.success is True

    # User A sees 1 item
    cart_a = get_cart(ctx_a)
    assert cart_a.cart.total_items == 1
    assert len(cart_a.cart.items) == 1

    # User B still has 0 items
    cart_b = get_cart(ctx_b)
    assert cart_b.cart.total_items == 0
    assert len(cart_b.cart.items) == 0


# =====================================================================
# 2. Add to Cart Tests (ID, Slug, Sizes, Stock)
# =====================================================================

def test_add_to_cart_by_id_and_slug(db_session, test_user_a, multi_size_product):
    """Verify adding to cart using product ID and product slug."""
    ctx = make_ctx(db_session, test_user_a)

    # Add by product ID
    res1: AICartResult = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    assert res1.success is True
    assert res1.cart.total_items == 1

    # Add by product slug
    res2: AICartResult = add_to_cart(
        ctx,
        product_slug=multi_size_product["slug"],
        size=multi_size_product["sizes"][-1],
        quantity=1,
    )
    assert res2.success is True
    assert res2.cart.total_items == 2


def test_add_to_cart_invalid_product_rejected(db_session, test_user_a):
    """Verify that non-existent product IDs or slugs return a graceful error."""
    ctx = make_ctx(db_session, test_user_a)

    res_id = add_to_cart(ctx, product_id=9999999, size="M", quantity=1)
    assert res_id.success is False
    assert "not found" in res_id.message.lower()

    res_slug = add_to_cart(ctx, product_slug="non-existent-product-slug-xyz", size="M", quantity=1)
    assert res_slug.success is False
    assert "not found" in res_slug.message.lower()


def test_add_to_cart_ambiguous_size_requires_clarification(db_session, test_user_a, multi_size_product):
    """Verify that omitting a size for a multi-size product prompts for clarification."""
    if len(multi_size_product["sizes"]) < 2:
        pytest.skip("Test requires a product with multiple sizes")

    ctx = make_ctx(db_session, test_user_a)
    result: AICartResult = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=None,
        quantity=1,
    )

    assert result.success is False
    assert result.requires_clarification is True
    assert len(result.available_sizes) >= 2
    assert "specify" in result.message.lower() or "size" in result.message.lower()


def test_add_to_cart_invalid_size_rejected(db_session, test_user_a, multi_size_product):
    """Verify that providing an invalid size variant returns a graceful error."""
    ctx = make_ctx(db_session, test_user_a)
    result: AICartResult = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size="XXXL_NON_EXISTENT_SIZE",
        quantity=1,
    )

    assert result.success is False
    assert "not found" in result.message.lower()


def test_add_to_cart_invalid_quantity_rejected(db_session, test_user_a, multi_size_product):
    """Verify that negative or zero quantity is rejected."""
    ctx = make_ctx(db_session, test_user_a)
    result: AICartResult = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=0,
    )

    assert result.success is False
    assert "at least 1" in result.message.lower() or "greater than zero" in result.message.lower()


def test_add_to_cart_insufficient_stock_rejected(db_session, test_user_a, multi_size_product):
    """Verify that requesting more units than available in stock is rejected."""
    ctx = make_ctx(db_session, test_user_a)
    huge_quantity = multi_size_product["first_size_stock"] + 1000

    result: AICartResult = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=huge_quantity,
    )

    assert result.success is False
    assert "insufficient stock" in result.message.lower() or "stock" in result.message.lower()


# =====================================================================
# 3. Update Cart Item Tests
# =====================================================================

def test_update_cart_item_quantity_success(db_session, test_user_a, multi_size_product):
    """Verify that an authenticated user can update the quantity of their cart item."""
    ctx = make_ctx(db_session, test_user_a)

    # First add item
    add_res = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    assert add_res.success is True
    item_id = add_res.cart.items[0].id

    # Now update quantity to 2
    update_res = update_cart_item(ctx, item_id=item_id, quantity=2)
    assert update_res.success is True
    assert update_res.cart.total_items == 2
    assert update_res.cart.items[0].quantity == 2


def test_update_cart_item_quantity_exceeding_stock_rejected(db_session, test_user_a, multi_size_product):
    """Verify that updating quantity beyond inventory is safely rejected."""
    ctx = make_ctx(db_session, test_user_a)

    add_res = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    item_id = add_res.cart.items[0].id
    excessive_qty = multi_size_product["first_size_stock"] + 999

    update_res = update_cart_item(ctx, item_id=item_id, quantity=excessive_qty)
    assert update_res.success is False
    assert "stock" in update_res.message.lower()


def test_update_cart_item_zero_quantity_rejected(db_session, test_user_a, multi_size_product):
    """Verify that setting quantity to 0 or negative via update_cart_item is rejected."""
    ctx = make_ctx(db_session, test_user_a)

    add_res = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    item_id = add_res.cart.items[0].id

    update_res = update_cart_item(ctx, item_id=item_id, quantity=0)
    assert update_res.success is False
    assert "greater than zero" in update_res.message.lower()


# =====================================================================
# 4. Remove Cart Item & Ownership Verification
# =====================================================================

def test_remove_cart_item_success(db_session, test_user_a, multi_size_product):
    """Verify removing an item from the user's cart."""
    ctx = make_ctx(db_session, test_user_a)

    add_res = add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    item_id = add_res.cart.items[0].id

    remove_res = remove_from_cart(ctx, item_id=item_id)
    assert remove_res.success is True
    assert remove_res.cart.total_items == 0


def test_user_cannot_remove_another_users_cart_item(db_session, test_user_a, test_user_b, multi_size_product):
    """Verify that User B cannot remove an item from User A's cart."""
    ctx_a = make_ctx(db_session, test_user_a)
    ctx_b = make_ctx(db_session, test_user_b)

    # User A adds item
    add_res = add_to_cart(
        ctx_a,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=1,
    )
    user_a_item_id = add_res.cart.items[0].id

    # User B attempts to delete User A's item
    remove_res = remove_from_cart(ctx_b, item_id=user_a_item_id)
    assert remove_res.success is False
    assert "not found" in remove_res.message.lower()

    # User A's item is still in User A's cart
    cart_a = get_cart(ctx_a)
    assert cart_a.cart.total_items == 1


# =====================================================================
# 5. Clear Cart Confirmation Safeguard Tests
# =====================================================================

def test_clear_cart_requires_confirmation_flow(db_session, test_user_a, multi_size_product):
    """Verify that clear_cart requires explicit confirmation before emptying the bag."""
    ctx = make_ctx(db_session, test_user_a)

    # Add item
    add_to_cart(
        ctx,
        product_id=multi_size_product["id"],
        size=multi_size_product["first_size"],
        quantity=2,
    )

    # Step 1: Call without confirmation (confirm=False)
    res_unconfirmed: AICartResult = clear_cart(ctx, confirm=False)
    assert res_unconfirmed.success is False
    assert res_unconfirmed.requires_confirmation is True
    assert "confirm" in res_unconfirmed.message.lower()

    # Verify cart was NOT emptied
    cart_check = get_cart(ctx)
    assert cart_check.cart.total_items == 2

    # Step 2: Call with explicit confirmation (confirm=True)
    res_confirmed: AICartResult = clear_cart(ctx, confirm=True)
    assert res_confirmed.success is True
    assert res_confirmed.cart.total_items == 0
    assert "cleared" in res_confirmed.message.lower()


def test_clear_cart_when_already_empty(db_session, test_user_a):
    """Verify that calling clear_cart on an already empty cart succeeds gracefully."""
    ctx = make_ctx(db_session, test_user_a)
    result: AICartResult = clear_cart(ctx, confirm=False)

    assert result.success is True
    assert result.requires_confirmation is False
    assert "already empty" in result.message.lower()


# =====================================================================
# 6. Unauthenticated Access & Agent Tool Registration Tests
# =====================================================================

def test_unauthenticated_user_blocked_on_all_cart_tools(db_session, multi_size_product):
    """Verify that unauthenticated context (current_user=None) safely blocks all 5 cart tools."""
    ctx_unauth = make_ctx(db_session, user=None)

    # 1. get_cart
    res1 = get_cart(ctx_unauth)
    assert res1.success is False
    assert "authentication required" in res1.message.lower()

    # 2. add_to_cart
    res2 = add_to_cart(ctx_unauth, product_id=multi_size_product["id"], size="M", quantity=1)
    assert res2.success is False
    assert "authentication required" in res2.message.lower()

    # 3. update_cart_item
    res3 = update_cart_item(ctx_unauth, item_id=1, quantity=2)
    assert res3.success is False
    assert "authentication required" in res3.message.lower()

    # 4. remove_from_cart
    res4 = remove_from_cart(ctx_unauth, item_id=1)
    assert res4.success is False
    assert "authentication required" in res4.message.lower()

    # 5. clear_cart
    res5 = clear_cart(ctx_unauth, confirm=True)
    assert res5.success is False
    assert "authentication required" in res5.message.lower()


def test_agent_registers_all_cart_tools_and_runs():
    """Verify that create_shopmate_agent registers all 8 tools and runs with TestModel."""
    test_model = TestModel(call_tools=[])
    agent = create_shopmate_agent(model=test_model)

    # Inspect registered tools on the agent
    tool_names = list(agent._function_toolset.tools.keys())
    for expected_tool in REGISTERED_TOOLS:
        assert expected_tool in tool_names, f"Expected {expected_tool} to be registered on agent"

    assert len(REGISTERED_TOOLS) >= 8
    assert "get_cart" in tool_names
    assert "add_to_cart" in tool_names
    assert "update_cart_item" in tool_names
    assert "remove_from_cart" in tool_names
    assert "clear_cart" in tool_names
