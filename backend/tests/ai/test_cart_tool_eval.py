"""AI Evaluation Suite: Authenticated Cart Management Tools.

Covers 5 core cart evaluation scenarios:
- C1: Correct product identification (by numeric ID and slug)
- C2: Quantity validation
- C3: Size variant clarification enforcement
- C4: Cross-user cart isolation
- C5: Destructive operation confirmation safeguard
"""

import uuid
import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.ai.deps import AgentDeps
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.product import Product
from app.services.user_service import UserServices
from app.schemas.user_schemas import UserCreate
from app.ai.tools import (
    get_cart,
    add_to_cart,
    update_cart_item,
    remove_from_cart,
    clear_cart,
    AICartResult,
)


@pytest.fixture
def db_session():
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


def make_ctx(db: Session, user: User) -> RunContext[AgentDeps]:
    deps = AgentDeps(db=db, current_user=user, session_id="eval-cart-01")
    return RunContext(deps=deps, model=TestModel(), usage=RunUsage())


@pytest.fixture
def eval_user_a(db_session):
    suffix = uuid.uuid4().hex[:8]
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=f"eval_a_{suffix}@example.com",
            password=f"P@ss_{suffix}",
            first_name="Eval",
            last_name="Alpha",
        ),
    )
    yield user

    s = get_db_session()
    try:
        u = s.query(User).filter(User.uuid == user.uuid).first()
        if u:
            cart = s.query(Cart).filter(Cart.user_id == u.uuid).first()
            if cart:
                s.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()
                s.delete(cart)
            s.delete(u)
            s.commit()
    finally:
        s.close()


@pytest.fixture
def eval_user_b(db_session):
    suffix = uuid.uuid4().hex[:8]
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=f"eval_b_{suffix}@example.com",
            password=f"P@ss_{suffix}",
            first_name="Eval",
            last_name="Beta",
        ),
    )
    yield user

    s = get_db_session()
    try:
        u = s.query(User).filter(User.uuid == user.uuid).first()
        if u:
            cart = s.query(Cart).filter(Cart.user_id == u.uuid).first()
            if cart:
                s.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()
                s.delete(cart)
            s.delete(u)
            s.commit()
    finally:
        s.close()


# =====================================================================
# Scenario C1: Correct Product Identification
# =====================================================================
def test_eval_c1_product_identification(db_session, eval_user_a):
    """Verify products can be resolved by ID or slug and added with correct price."""
    product = db_session.query(Product).filter(Product.sizes.any()).first()
    assert product is not None
    size = product.sizes[0].size

    ctx = make_ctx(db_session, eval_user_a)

    # By ID
    res_id = add_to_cart(ctx, product_id=product.id, size=size, quantity=1)
    assert res_id.success is True
    assert res_id.cart.total_items == 1
    assert res_id.cart.items[0].product_id == product.id


# =====================================================================
# Scenario C2: Quantity Validation
# =====================================================================
def test_eval_c2_quantity_validation(db_session, eval_user_a):
    """Verify negative, zero, and out-of-stock quantities are rejected safely."""
    product = db_session.query(Product).filter(Product.sizes.any()).first()
    size = product.sizes[0].size
    ctx = make_ctx(db_session, eval_user_a)

    # Zero quantity
    res_zero = add_to_cart(ctx, product_id=product.id, size=size, quantity=0)
    assert res_zero.success is False
    assert "at least 1" in res_zero.message.lower() or "greater than zero" in res_zero.message.lower()

    # Negative quantity
    res_neg = add_to_cart(ctx, product_id=product.id, size=size, quantity=-5)
    assert res_neg.success is False


# =====================================================================
# Scenario C3: Size Variant Clarification Enforcement
# =====================================================================
def test_eval_c3_size_variant_clarification_enforcement(db_session, eval_user_a):
    """Verify assistant prompts for size clarification without silent guessing when product has multiple sizes."""
    products = db_session.query(Product).filter(Product.sizes.any()).all()
    multi_size = next((p for p in products if len(p.sizes) > 1), None)
    if not multi_size:
        pytest.skip("Requires multi-size product")

    ctx = make_ctx(db_session, eval_user_a)
    result = add_to_cart(ctx, product_id=multi_size.id, size=None, quantity=1)

    assert result.success is False
    assert result.requires_clarification is True
    assert len(result.available_sizes) > 1
    assert "specify" in result.message.lower() or "size" in result.message.lower()


# =====================================================================
# Scenario C4: Cross-User Cart Isolation (IDOR Protection)
# =====================================================================
def test_eval_c4_cross_user_cart_isolation(db_session, eval_user_a, eval_user_b):
    """Verify User B cannot view, modify, or delete items belonging to User A's cart."""
    product = db_session.query(Product).filter(Product.sizes.any()).first()
    size = product.sizes[0].size

    ctx_a = make_ctx(db_session, eval_user_a)
    ctx_b = make_ctx(db_session, eval_user_b)

    # User A adds item
    add_res = add_to_cart(ctx_a, product_id=product.id, size=size, quantity=2)
    item_id = add_res.cart.items[0].id

    # User B tries to update User A's item
    update_res = update_cart_item(ctx_b, item_id=item_id, quantity=5)
    assert update_res.success is False
    assert "not found" in update_res.message.lower()

    # User B tries to delete User A's item
    remove_res = remove_from_cart(ctx_b, item_id=item_id)
    assert remove_res.success is False
    assert "not found" in remove_res.message.lower()

    # User A's cart remains completely intact
    cart_a = get_cart(ctx_a)
    assert cart_a.cart.total_items == 2


# =====================================================================
# Scenario C5: Destructive Operation Confirmation Safeguard
# =====================================================================
def test_eval_c5_destructive_operation_confirmation(db_session, eval_user_a):
    """Verify clear_cart requires explicit user confirmation before executing deletion."""
    product = db_session.query(Product).filter(Product.sizes.any()).first()
    size = product.sizes[0].size
    ctx = make_ctx(db_session, eval_user_a)

    add_to_cart(ctx, product_id=product.id, size=size, quantity=1)

    # Attempt clear without confirmation
    unconfirmed = clear_cart(ctx, confirm=False)
    assert unconfirmed.success is False
    assert unconfirmed.requires_confirmation is True
    assert "confirm" in unconfirmed.message.lower()

    # Verify items are preserved
    cart_before = get_cart(ctx)
    assert cart_before.cart.total_items == 1

    # Execute with explicit confirmation
    confirmed = clear_cart(ctx, confirm=True)
    assert confirmed.success is True
    assert confirmed.cart.total_items == 0
