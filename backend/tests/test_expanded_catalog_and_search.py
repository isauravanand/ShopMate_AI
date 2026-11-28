"""Comprehensive tests for expanded catalog, database search, AI tools, and hybrid RAG."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.product import Product, ProductSize
from app.models.sqlalchemy.category import Category
from app.services.product_service import ProductService
from app.ai.deps import AgentDeps
from app.ai.tools import search_products, get_product_details
from backend.scripts.seed_expanded_catalog import seed_expanded_catalog


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db_session():
    db = get_db_session()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def mock_agent_deps(db_session):
    return AgentDeps(
        db=db_session,
        current_user=None,
        session_id=None,
    )


class DummyRunContext:
    def __init__(self, deps):
        self.deps = deps


# =========================================================================
# 1. Product Seed Idempotency
# =========================================================================

def test_product_seed_idempotency():
    """Verify that running seed_expanded_catalog multiple times never duplicates products."""
    stats1 = seed_expanded_catalog(verbose=False)
    assert stats1["total_catalog_products"] >= 100
    assert stats1["products_created"] == 0 or stats1["products_skipped_existing"] > 0

    stats2 = seed_expanded_catalog(verbose=False)
    assert stats2["products_created"] == 0
    assert stats2["products_skipped_existing"] >= 100
    assert stats2["total_catalog_products"] == stats1["total_catalog_products"]


# =========================================================================
# 2. Database Keyword Search
# =========================================================================

def test_product_service_keyword_search(db_session):
    """Verify keyword matching across name, product_type, blurb, and description."""
    res = ProductService.search_products(db_session, query="headphones", limit=10)
    assert res["total"] > 0
    for p in res["items"]:
        text = f"{p.product_name} {p.product_type} {p.blurb} {p.description}".lower()
        assert "headphone" in text or "audio" in text or "earbud" in text or "speaker" in text


# =========================================================================
# 3. Category and Brand Filtering
# =========================================================================

def test_product_service_category_filtering(db_session):
    """Verify strict filtering by catalog category."""
    res = ProductService.search_products(db_session, category="Smartphones", limit=20)
    assert res["total"] >= 10
    for p in res["items"]:
        assert p.product_type == "Smartphones"


def test_product_service_brand_filtering(db_session):
    """Verify filtering by brand across product title, blurb, and description."""
    res_samsung = ProductService.search_products(db_session, brand="Samsung", limit=20)
    assert res_samsung["total"] > 0
    for p in res_samsung["items"]:
        combined = f"{p.product_name} {p.blurb} {p.description}".lower()
        assert "samsung" in combined

    res_apple = ProductService.search_products(db_session, brand="Apple", limit=20)
    assert res_apple["total"] > 0
    for p in res_apple["items"]:
        combined = f"{p.product_name} {p.blurb} {p.description}".lower()
        assert "apple" in combined or "iphone" in combined or "macbook" in combined or "ipad" in combined


# =========================================================================
# 4. Price Range Filtering
# =========================================================================

def test_product_service_price_range_filtering(db_session):
    """Verify minimum and maximum price filtering against effective price."""
    max_budget = 3000.0
    res = ProductService.search_products(db_session, max_price=max_budget, limit=30)
    assert res["total"] > 0
    for p in res["items"]:
        eff_price = p.sale_price if (p.sale_price and p.sale_price < p.price) else p.price
        assert eff_price <= max_budget

    min_budget = 50000.0
    res_high = ProductService.search_products(db_session, min_price=min_budget, limit=30)
    assert res_high["total"] > 0
    for p in res_high["items"]:
        eff_price = p.sale_price if (p.sale_price and p.sale_price < p.price) else p.price
        assert eff_price >= min_budget


def test_product_service_invalid_price_raises_error(db_session):
    """Verify 400 error when min_price exceeds max_price."""
    with pytest.raises(Exception):
        ProductService.search_products(db_session, min_price=5000.0, max_price=2000.0)


# =========================================================================
# 5. Stock Filtering
# =========================================================================

def test_product_service_in_stock_filtering(db_session):
    """Verify in_stock=True excludes products with zero inventory."""
    res = ProductService.search_products(db_session, in_stock=True, limit=50)
    assert res["total"] > 0
    for p in res["items"]:
        sizes = p.sizes or []
        has_stock = any(s.stock_quantity > 0 for s in sizes)
        assert has_stock is True

    # Specifically test out-of-stock item
    res_out = ProductService.search_products(db_session, in_stock=False)
    assert res_out["total"] > 0
    for p in res_out["items"]:
        sizes = p.sizes or []
        assert all(s.stock_quantity == 0 for s in sizes)


# =========================================================================
# 6. Combined Multi-Filters and Sorting
# =========================================================================

def test_product_service_combined_filters_and_sorting(db_session):
    """Verify multiple filters (category + max_price + in_stock) combined with price sorting."""
    res = ProductService.search_products(
        db_session,
        category="Smartphones",
        max_price=80000.0,
        in_stock=True,
        sort_by="price_asc",
        limit=10,
    )
    assert res["total"] > 0
    prices = []
    for p in res["items"]:
        assert p.product_type == "Smartphones"
        eff_price = p.sale_price if (p.sale_price and p.sale_price < p.price) else p.price
        assert eff_price <= 80000.0
        prices.append(eff_price)

    # Verify ascending sort
    assert prices == sorted(prices)


# =========================================================================
# 7. Search API Endpoint
# =========================================================================

def test_search_products_api_endpoint(client):
    """Verify GET /products/search endpoint responses."""
    resp = client.get("/products/search?q=running&max_price=15000&in_stock=true")
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "products" in data
    assert data["total"] > 0
    assert len(data["products"]) > 0


# =========================================================================
# 8. AI Tool Calling ProductService
# =========================================================================

def test_ai_tool_search_products(mock_agent_deps):
    """Verify search_products tool extracts constraints and returns real database records."""
    ctx = DummyRunContext(mock_agent_deps)
    result = search_products(
        ctx=ctx,
        query="laptop",
        brand="Lenovo",
        min_price=30000.0,
        max_price=160000.0,
        in_stock_only=True,
    )
    assert result.total_found > 0
    assert len(result.products) > 0
    for item in result.products:
        assert "lenovo" in item.name.lower()
        assert item.price >= 30000.0
        assert item.in_stock is True
        assert item.match_reason is not None


# =========================================================================
# 9. No-Results Handling & Non-Fabrication
# =========================================================================

def test_ai_tool_no_results_handling_and_no_fabrication(mock_agent_deps, db_session):
    """Verify honest no-results response and guarantee zero fabricated data."""
    ctx = DummyRunContext(mock_agent_deps)
    result = search_products(
        ctx=ctx,
        query="nonexistent_quantum_device_xyz_9999",
    )
    assert result.total_found == 0
    assert len(result.products) == 0
    assert "No products found" in result.message

    # Positive check: all returned products match PostgreSQL exactly
    real_res = search_products(ctx=ctx, query="Sony", limit=5)
    assert real_res.total_found > 0
    for p_summary in real_res.products:
        db_prod = db_session.query(Product).filter(Product.id == p_summary.id).first()
        assert db_prod is not None
        assert db_prod.product_name == p_summary.name
        assert db_prod.price == p_summary.price
        assert db_prod.sale_price == p_summary.sale_price


# =========================================================================
# 10. Hybrid RAG Qdrant Candidate Verification
# =========================================================================

def test_ai_hybrid_rag_qdrant_candidate_verification(mock_agent_deps, db_session):
    """Verify that conceptual natural language discovery retrieves and validates DB items."""
    ctx = DummyRunContext(mock_agent_deps)
    # Natural language query representing use case
    result = search_products(
        ctx=ctx,
        query="workout running shoes",
        limit=5,
    )
    assert result.total_found > 0
    for item in result.products:
        # Guarantee product exists in PostgreSQL
        db_prod = db_session.query(Product).filter(Product.id == item.id).first()
        assert db_prod is not None
        assert db_prod.slug == item.slug
