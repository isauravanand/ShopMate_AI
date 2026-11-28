"""AI Evaluation Suite: Product Recommendations.

Covers 5 core recommendation scenarios:
- R1: Catalog grounding
- R2: Zero product hallucination rate
- R3: Budget constraint compliance
- R4: Relevant alternative recommendations
- R5: Authoritative price consistency
"""

import pytest
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.ai.deps import AgentDeps
from app.ai.tools import get_product_recommendations, RecommendationResult
from app.models.sqlalchemy.product import Product


@pytest.fixture
def db_session():
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


def make_ctx(db: Session) -> RunContext[AgentDeps]:
    deps = AgentDeps(db=db, session_id="eval-rec-01")
    return RunContext(deps=deps, model=TestModel(), usage=RunUsage())


# =====================================================================
# Scenario R1: Catalog Grounding
# =====================================================================
def test_eval_r1_catalog_grounding(db_session):
    """Verify that 100% of recommendations correspond to real rows in PostgreSQL."""
    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="classic cotton t-shirt",
        limit=5,
    )

    assert result.total_found > 0
    for rec in result.recommendations:
        db_p = db_session.query(Product).filter(Product.id == rec.id).first()
        assert db_p is not None, f"Recommended product ID {rec.id} does not exist in database"
        assert db_p.slug == rec.slug
        assert db_p.product_name == rec.name


# =====================================================================
# Scenario R2: Zero Product Hallucination Rate
# =====================================================================
def test_eval_r2_zero_product_hallucination_rate(db_session):
    """Verify hallucination rate is 0%: no synthetic or ungrounded product slugs are emitted."""
    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="luxurious winter sweater",
        limit=5,
    )

    all_db_slugs = {p.slug for p in db_session.query(Product.slug).all()}
    for rec in result.recommendations:
        assert rec.slug in all_db_slugs, f"Hallucinated slug detected: {rec.slug}"


# =====================================================================
# Scenario R3: Budget Constraint Compliance
# =====================================================================
def test_eval_r3_budget_constraint_compliance(db_session):
    """Verify that recommendations strictly respect customer budget constraints."""
    ctx = make_ctx(db_session)
    max_budget = 120.0
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="shoes",
        max_budget=max_budget,
        limit=5,
    )

    assert result.total_found > 0
    for rec in result.recommendations:
        effective_price = rec.sale_price if rec.sale_price is not None else rec.price
        assert effective_price <= max_budget, f"Recommended item {rec.name} exceeded budget ${max_budget}: ${effective_price}"


# =====================================================================
# Scenario R4: Relevant Alternative Recommendations
# =====================================================================
def test_eval_r4_relevant_alternative_recommendations(db_session):
    """Verify that asking for alternatives to a target slug does not include the target slug itself."""
    target_prod = db_session.query(Product).first()
    assert target_prod is not None

    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        target_slug=target_prod.slug,
        limit=4,
    )

    rec_slugs = [r.slug for r in result.recommendations]
    assert target_prod.slug not in rec_slugs, "Target product was improperly included in its own alternatives list"


# =====================================================================
# Scenario R5: Authoritative Price Consistency
# =====================================================================
def test_eval_r5_authoritative_price_consistency(db_session):
    """Verify that prices returned in recommendations match PostgreSQL source records exactly."""
    ctx = make_ctx(db_session)
    result: RecommendationResult = get_product_recommendations(
        ctx,
        user_requirement="shoes",
        limit=5,
    )

    assert result.total_found > 0
    for rec in result.recommendations:
        db_p = db_session.query(Product).filter(Product.id == rec.id).first()
        assert db_p is not None
        assert round(rec.price, 2) == round(db_p.price, 2)
        if db_p.sale_price is not None:
            assert rec.sale_price is not None
            assert round(rec.sale_price, 2) == round(db_p.sale_price, 2)
