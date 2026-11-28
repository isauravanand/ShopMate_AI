import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from app.db import get_db_session
from app.ai.deps import AgentDeps
from app.ai.agent import create_shopmate_agent
from app.ai.tools import (
    search_products,
    get_product_details,
    get_product_recommendations,
    SearchProductsResult,
    ProductDetailResult,
    RecommendationResult,
)
from app.models.sqlalchemy.product import Product


@pytest.fixture
def db_session():
    """Provides a dedicated SQLAlchemy session that is closed after each test."""
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


def make_ctx(db, user=None) -> RunContext[AgentDeps]:
    """Helper to construct a type-safe RunContext for unit testing tools without an LLM."""
    deps = AgentDeps(db=db, current_user=user, session_id="test-session-42")
    return RunContext(deps=deps, model=TestModel(), usage=RunUsage())


# =====================================================================
# 1. Product Search Tests
# =====================================================================

def test_search_products_returns_actual_catalog_products(db_session):
    """Verify that search_products returns actual products from PostgreSQL."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, query="sneaker", limit=5)

    assert result is not None
    assert result.total_found > 0
    assert len(result.products) > 0
    for prod in result.products:
        assert prod.id is not None
        assert prod.slug is not None
        assert prod.name is not None
        assert prod.price > 0
        assert "sneaker" in prod.name.lower() or "sneaker" in (prod.blurb or "").lower() or prod.category == "Shoes"


def test_search_products_no_results_handled_gracefully(db_session):
    """Verify that an unmatched search returns an empty list and a clean message, not an error."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, query="xyz_non_existent_luxury_coat_99999")

    assert result.total_found == 0
    assert len(result.products) == 0
    assert "No products found" in (result.message or "")


def test_search_products_category_filtering(db_session):
    """Verify category filtering strictly returns items matching the requested category."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, category="Shoes", limit=10)

    assert result.total_found > 0
    for prod in result.products:
        assert prod.category == "Shoes"


def test_search_products_price_filtering(db_session):
    """Verify price range filtering respects minimum and maximum budget bounds."""
    ctx = make_ctx(db_session)
    min_p, max_p = 50.0, 150.0
    result: SearchProductsResult = search_products(ctx, min_price=min_p, max_price=max_p, limit=10)

    assert result.total_found > 0
    for prod in result.products:
        effective_price = prod.sale_price if prod.sale_price is not None else prod.price
        assert min_p <= effective_price <= max_p


def test_search_products_on_sale_filter(db_session):
    """Verify that on_sale_only returns strictly discounted products."""
    ctx = make_ctx(db_session)
    result: SearchProductsResult = search_products(ctx, on_sale_only=True, limit=10)

    if result.total_found > 0:
        for prod in result.products:
            assert prod.sale_price is not None
            assert prod.sale_price < prod.price


def test_search_products_invalid_arguments_rejected(db_session):
    """Verify that invalid bounds raise ValueError."""
    ctx = make_ctx(db_session)

    with pytest.raises(ValueError, match="min_price cannot be negative"):
        search_products(ctx, min_price=-10.0)

    with pytest.raises(ValueError, match="max_price cannot be negative"):
        search_products(ctx, max_price=-5.0)

    with pytest.raises(ValueError, match="cannot exceed max_price"):
        search_products(ctx, min_price=100.0, max_price=50.0)


# =====================================================================
# 2. Product Detail Tests
# =====================================================================

def test_get_product_details_valid_slug(db_session):
    """Verify get_product_details retrieves full product specifications, variants, and stock."""
    # Find an existing product in DB
    existing = db_session.query(Product).first()
    assert existing is not None

    ctx = make_ctx(db_session)
    result: ProductDetailResult = get_product_details(ctx, product_identifier=existing.slug)

    assert result.found is True
    assert result.id == existing.id
    assert result.slug == existing.slug
    assert result.name == existing.product_name
    assert result.price == existing.price
    assert result.product_type == existing.product_type
    assert isinstance(result.variants, list)
    assert result.message == "Product retrieved successfully."


def test_get_product_details_valid_numeric_id(db_session):
    """Verify get_product_details also resolves by numeric ID string."""
    existing = db_session.query(Product).first()
    assert existing is not None

    ctx = make_ctx(db_session)
    result: ProductDetailResult = get_product_details(ctx, product_identifier=str(existing.id))

    assert result.found is True
    assert result.slug == existing.slug


def test_get_product_details_invalid_slug_handled_safely(db_session):
    """Verify querying a non-existent identifier returns found=False with a friendly message."""
    ctx = make_ctx(db_session)
    result: ProductDetailResult = get_product_details(ctx, product_identifier="non-existent-product-slug-88888")

    assert result.found is False
    assert result.name is None
    assert "was not found" in (result.message or "")


def test_get_product_details_empty_identifier_rejected(db_session):
    """Verify empty string identifier raises ValueError."""
    ctx = make_ctx(db_session)
    with pytest.raises(ValueError, match="must not be empty"):
        get_product_details(ctx, product_identifier="   ")


# =====================================================================
# 3. Product Recommendations Tests
# =====================================================================

def test_get_product_recommendations_by_requirement(db_session):
    """Verify recommendations are grounded in catalog products matching customer query."""
    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="shoes",
        category="Shoes",
        max_budget=150.0,
        limit=4,
    )

    assert result.total_found > 0
    assert len(result.recommendations) <= 4
    for item in result.recommendations:
        eff_price = item.sale_price or item.price
        assert eff_price <= 150.0
        assert item.category == "Shoes"
    assert "Selected from our catalog" in result.rationale


def test_get_product_recommendations_alternatives_to_target_slug(db_session):
    """Verify recommendations for an alternative exclude the target product itself."""
    target = db_session.query(Product).first()
    assert target is not None

    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="similar alternative items",
        target_slug=target.slug,
        limit=3,
    )

    # Must not contain the target product itself
    rec_slugs = [r.slug for r in result.recommendations]
    assert target.slug not in rec_slugs
    if result.total_found > 0:
        assert f"Recommended alternatives to '{target.product_name}'" in result.rationale


def test_get_product_recommendations_invalid_arguments_rejected(db_session):
    """Verify invalid recommendation parameters are rejected."""
    ctx = make_ctx(db_session)

    with pytest.raises(ValueError, match="Either user_requirement or target_slug must be provided"):
        get_product_recommendations(ctx, user_requirement="")

    with pytest.raises(ValueError, match="max_budget cannot be negative"):
        get_product_recommendations(ctx, user_requirement="shoes", max_budget=-20.0)


# =====================================================================
# 4. Agent Integration with Tools (Mocked Execution)
# =====================================================================

@pytest.mark.anyio
async def test_agent_initialization_includes_all_three_tools(db_session):
    """Verify that create_shopmate_agent registers all 3 catalog tools."""
    agent = create_shopmate_agent(model=TestModel())

    registered_tool_names = list(agent._function_toolset.tools.keys())
    assert "search_products" in registered_tool_names
    assert "get_product_details" in registered_tool_names
    assert "get_product_recommendations" in registered_tool_names


@pytest.mark.anyio
async def test_agent_run_invokes_tools_with_deps(db_session):
    """Verify that the agent runs asynchronously with AgentDeps and mock model."""
    agent = create_shopmate_agent(model=TestModel(call_tools=['search_products'], custom_output_text="I found 3 pairs of running shoes."))
    deps = AgentDeps(db=db_session, session_id="test-session")

    response = await agent.run("Find me casual sneakers under $100", deps=deps)
    assert response.output == "I found 3 pairs of running shoes."
    # Verify session is still alive during agent execution
    assert db_session.is_active
