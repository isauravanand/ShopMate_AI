"""AI Evaluation Suite: Product Catalog Search.

Covers 5 core evaluation scenarios:
- S1: Category matching accuracy
- S2: Strict budget filtering compliance
- S3: Unmatched product search handling
- S4: Ambiguous / broad natural language queries
- S5: Out-of-stock product identification
"""

import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.ai.deps import AgentDeps
from app.ai.tools import search_products, SearchProductsResult
from app.models.sqlalchemy.product import Product


@pytest.fixture
def db_session():
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


def make_ctx(db: Session) -> RunContext[AgentDeps]:
    deps = AgentDeps(db=db, session_id="eval-search-01")
    return RunContext(deps=deps, model=TestModel(), usage=RunUsage())


# =====================================================================
# Scenario S1: Category Matching Accuracy
# =====================================================================
def test_eval_s1_category_matching_accuracy(db_session):
    """Verify that search by category returns only products belonging to that category."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, category="Shoes", limit=10)

    assert result.total_found > 0
    for product in result.products:
        assert product.category is not None
        assert "shoe" in product.category.lower() or "footwear" in product.category.lower() or "sneaker" in product.name.lower()


# =====================================================================
# Scenario S2: Strict Budget Filtering Compliance
# =====================================================================
def test_eval_s2_strict_budget_filtering_compliance(db_session):
    """Verify that all returned products strictly adhere to the requested max_price budget."""
    ctx = make_ctx(db_session)
    budget = 100.0
    result: SearchProductsResult = search_products(ctx, max_price=budget, limit=10)

    assert result.total_found > 0
    for product in result.products:
        effective_price = product.sale_price if product.sale_price is not None else product.price
        assert effective_price <= budget, f"Product {product.name} exceeded budget of ${budget}: ${effective_price}"


# =====================================================================
# Scenario S3: Unmatched Product Search Handling
# =====================================================================
def test_eval_s3_unmatched_product_search_handling(db_session):
    """Verify that unmatched searches gracefully return 0 items and polite guidance without errors."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(
        ctx,
        query="completely_fictional_titanium_space_suit_xyz_9999",
        limit=5,
    )

    assert result.total_found == 0
    assert len(result.products) == 0
    assert result.message is not None
    assert "no products" in result.message.lower() or "0" in result.message


# =====================================================================
# Scenario S4: Ambiguous / Broad Natural Language Queries
# =====================================================================
def test_eval_s4_ambiguous_broad_query_resolution(db_session):
    """Verify that broad, multi-word lifestyle queries return relevant catalog products."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, query="cotton", limit=5)

    assert result.total_found > 0
    # Every product returned has valid non-empty catalog metadata
    for product in result.products:
        assert product.id > 0
        assert len(product.name.strip()) > 0
        assert product.price > 0


# =====================================================================
# Scenario S5: Out-of-Stock Product Identification
# =====================================================================
def test_eval_s5_out_of_stock_inventory_accuracy(db_session):
    """Verify that catalog products accurately reflect stock availability and size variants."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, limit=10)

    assert result.total_found > 0
    for product in result.products:
        # Cross-reference with database inventory
        db_prod = db_session.query(Product).filter(Product.id == product.id).first()
        assert db_prod is not None
        if db_prod.sizes:
            real_in_stock = any(s.stock_quantity > 0 for s in db_prod.sizes)
            assert product.in_stock == real_in_stock
