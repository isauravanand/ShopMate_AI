"""AI Agent Tools for catalog search, product detail retrieval, and recommendations.

All tools interact with the database strictly through the request-scoped SQLAlchemy Session
provided in AgentDeps. Raw SQL execution is forbidden.
"""

from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import or_, and_, func
from sqlalchemy.orm import Session
from fastapi import HTTPException
from pydantic_ai import RunContext, Agent

from app.ai.deps import AgentDeps
from app.models.sqlalchemy.product import Product, ProductSize
from app.models.sqlalchemy.category import Category
from app.services.cart_service import CartService
from app.schemas.cart_schemas import CartItemAdd, CartResponse


# =====================================================================
# Pydantic Schemas for Tool Inputs & Outputs
# =====================================================================

class ProductVariantInfo(BaseModel):
    """Inventory and size variant details for a product."""
    model_config = ConfigDict(from_attributes=True)

    size_id: Optional[int] = Field(None, description="Internal size record ID")
    size: str = Field(..., description="Size label, e.g. 'S', 'M', '10'")
    stock_quantity: int = Field(0, description="Available stock quantity for this size")
    in_stock: bool = Field(True, description="True if stock_quantity > 0")


class ProductSummary(BaseModel):
    """Concise product representation returned in search and recommendation lists."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Product database ID")
    slug: str = Field(..., description="URL-friendly product slug")
    name: str = Field(..., description="Official product title")
    category: Optional[str] = Field(None, description="Primary product type or category")
    price: float = Field(..., description="Regular retail price in INR")
    sale_price: Optional[float] = Field(None, description="Discounted sale price in INR, if applicable")
    blurb: Optional[str] = Field(None, description="Brief one-line summary")
    image_url: Optional[str] = Field(None, description="Image URL")
    available_sizes: List[str] = Field(default_factory=list, description="List of currently available sizes")
    in_stock: bool = Field(True, description="True if at least one size variant has stock")
    match_reason: Optional[str] = Field(None, description="Factual explanation of why this product matches the customer request")
    specifications: Optional[dict] = Field(None, description="Authoritative structured technical specifications from PostgreSQL")


class SearchProductsResult(BaseModel):
    """Structured result set for catalog searches."""
    total_found: int = Field(..., description="Total matching products in this result set")
    products: List[ProductSummary] = Field(default_factory=list, description="Matching products list")
    message: Optional[str] = Field(None, description="Contextual message or advice for the customer")


class ProductDetailResult(BaseModel):
    """Comprehensive details for an individual catalog product."""
    found: bool = Field(..., description="Whether the product exists in the catalog")
    id: Optional[int] = Field(None, description="Product database ID")
    slug: Optional[str] = Field(None, description="URL-friendly product slug")
    name: Optional[str] = Field(None, description="Official product title")
    product_type: Optional[str] = Field(None, description="Product category / type")
    description: Optional[str] = Field(None, description="Complete editorial description")
    blurb: Optional[str] = Field(None, description="Brief summary")
    price: Optional[float] = Field(None, description="Regular retail price in INR")
    sale_price: Optional[float] = Field(None, description="Sale price in INR, if on sale")
    image_url: Optional[str] = Field(None, description="Image URL")
    categories: List[str] = Field(default_factory=list, description="Associated categories")
    variants: List[ProductVariantInfo] = Field(default_factory=list, description="Available size variants and stock")
    total_stock: int = Field(0, description="Total inventory count across all sizes")
    in_stock: bool = Field(False, description="True if total_stock > 0")
    specifications: Optional[dict] = Field(None, description="Authoritative structured technical specifications from PostgreSQL")
    message: Optional[str] = Field(None, description="Status or not-found notification message")


class RecommendationResult(BaseModel):
    """Curated product recommendations grounded in catalog inventory."""
    total_found: int = Field(..., description="Number of recommended items")
    recommendations: List[ProductSummary] = Field(default_factory=list, description="Recommended products")
    rationale: str = Field(..., description="Factual explanation for why these items fit the requirement")
    message: Optional[str] = Field(None, description="Additional customer advisory")


# =====================================================================
# Pydantic Schemas for Cart Management Tools
# =====================================================================

class AICartItemInfo(BaseModel):
    """Detailed information for an individual item inside the customer's cart."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Cart item ID")
    product_id: int = Field(..., description="Product ID")
    product_slug: Optional[str] = Field(None, description="Product URL slug")
    product_name: str = Field(..., description="Official product title")
    product_type: Optional[str] = Field(None, description="Product category / type")
    image_url: Optional[str] = Field(None, description="Image URL")
    size: Optional[str] = Field(None, description="Selected size variant (e.g. 'M', 'One Size')")
    quantity: int = Field(..., description="Quantity in cart")
    price: float = Field(..., description="Unit price in USD")
    subtotal: float = Field(..., description="Subtotal amount for this line item in USD")


class AICartSummary(BaseModel):
    """Complete summary of the customer's shopping cart."""
    items: List[AICartItemInfo] = Field(default_factory=list, description="Line items currently in the cart")
    total_items: int = Field(0, description="Total number of physical items in the cart")
    subtotal: float = Field(0.0, description="Order subtotal in USD")
    tax: float = Field(0.0, description="Calculated tax based on configurable system rate")
    total: float = Field(0.0, description="Grand total in USD")


class AICartResult(BaseModel):
    """Standardized response schema returned by all AI cart management tools."""
    success: bool = Field(..., description="Whether the requested cart operation completed successfully")
    cart: Optional[AICartSummary] = Field(None, description="Updated cart summary, if available")
    message: str = Field(..., description="Customer-facing confirmation, advisory, or error message")
    requires_clarification: bool = Field(
        False,
        description="True if the request is ambiguous (e.g. missing required size variant) and needs clarification",
    )
    available_sizes: List[str] = Field(
        default_factory=list,
        description="List of available sizes when clarification is requested",
    )
    requires_confirmation: bool = Field(
        False,
        description="True if the action is destructive (e.g. clearing cart) and requires explicit user confirmation",
    )


class KnowledgeChunkInfo(BaseModel):
    """Concise representation of a retrieved knowledge passage."""
    chunk_id: str = Field(..., description="Unique chunk identifier")
    title: str = Field(..., description="Document or article title")
    source: str = Field(..., description="Source citation")
    document_type: str = Field(..., description="Document category")
    content: str = Field(..., description="Retrieved passage text")
    score: float = Field(..., description="Cosine similarity score")
    citation: str = Field(..., description="Formatted markdown citation")
    is_verified: bool = Field(False, description="Whether this policy has been verified with merchant operations")
    verification_status: str = Field("DEMO_UNVERIFIED", description="Verification label ('VERIFIED', 'DEMO_UNVERIFIED')")


class KnowledgeBaseResult(BaseModel):
    """Result returned by search_knowledge_base tool."""
    query: str = Field(..., description="Original search query")
    total_found: int = Field(0, description="Total matching passages retrieved")
    chunks: List[KnowledgeChunkInfo] = Field(default_factory=list, description="Retrieved passages")
    has_results: bool = Field(False, description="True if at least one passage met relevance threshold")
    message: str = Field(..., description="Informative status or advisory message")


# =====================================================================
# Helper Mappers
# =====================================================================

def _map_product_to_summary(p: Product, match_reason: Optional[str] = None) -> ProductSummary:
    sizes = p.sizes or []
    in_stock_sizes = [s.size for s in sizes if s.stock_quantity > 0]
    # If no explicit size inventory is tracked, list all size names or default True
    available_sizes = in_stock_sizes if in_stock_sizes else [s.size for s in sizes]
    in_stock = (len(in_stock_sizes) > 0) if sizes else True

    effective_price = p.sale_price if (p.sale_price and p.sale_price < p.price) else p.price
    reason = match_reason
    if not reason:
        reason_parts = [f"Available at ₹{effective_price:,.0f}"]
        if p.sale_price and p.sale_price < p.price:
            discount_pct = int(round((1 - p.sale_price / p.price) * 100))
            reason_parts.append(f"on sale ({discount_pct}% off)")
        if p.blurb:
            reason_parts.append(p.blurb)
        reason = "; ".join(reason_parts)

    return ProductSummary(
        id=p.id,
        slug=p.slug,
        name=p.product_name,
        category=p.product_type,
        price=p.price,
        sale_price=p.sale_price,
        blurb=p.blurb,
        image_url=p.image_url,
        available_sizes=available_sizes,
        in_stock=in_stock,
        match_reason=reason,
        specifications=getattr(p, "specifications", None),
    )


def _format_cart_summary(cart_response: CartResponse) -> AICartSummary:
    """Transform CartResponse from CartService into AICartSummary schema."""
    items: List[AICartItemInfo] = []
    for item in cart_response.items:
        prod = item.product
        items.append(
            AICartItemInfo(
                id=item.id,
                product_id=item.product_id,
                product_slug=prod.slug if prod else None,
                product_name=prod.product_name if prod else f"Product #{item.product_id}",
                product_type=prod.product_type if prod else None,
                image_url=prod.image_url if prod else None,
                size=item.size if item.size else None,
                quantity=item.quantity,
                price=item.price,
                subtotal=item.subtotal,
            )
        )
    return AICartSummary(
        items=items,
        total_items=cart_response.total_items,
        subtotal=cart_response.subtotal,
        tax=cart_response.tax,
        total=cart_response.total,
    )


# =====================================================================
# Tool Implementations
# =====================================================================

def search_products(
    ctx: RunContext[AgentDeps],
    query: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    on_sale_only: Optional[bool] = None,
    in_stock_only: Optional[bool] = None,
    sort_by: Optional[str] = "default",
    limit: int = 10,
    offset: int = 0,
) -> SearchProductsResult:
    """Search the ShopMate catalog using keywords, category, brand, budget bounds, in-stock status, and sale filters.

    Args:
        ctx: Pydantic AI RunContext containing request-scoped AgentDeps.
        query: Optional search keyword matching title, blurb, description, specifications, or category.
        category: Optional category filter, e.g. 'Smartphones', 'Laptops', 'Audio & Headphones', 'Electronics', 'Fashion', 'Home & Kitchen', 'Sports & Fitness', 'Accessories'.
        brand: Optional brand name filter, e.g. 'Apple', 'Samsung', 'Sony', 'Nike', 'Dell', 'HP', 'Lenovo', 'boAt', 'Asics', 'Dyson'.
        min_price: Minimum price filter in INR (₹, >= 0).
        max_price: Maximum price filter in INR (₹, >= 0).
        on_sale_only: If True, only products with an active discount/sale price are returned.
        in_stock_only: If True, only products with available inventory are returned.
        sort_by: Optional sort order ('price_asc', 'price_desc', 'newest', 'popularity', 'default').
        limit: Maximum products to return (default 10, max 20).
        offset: Pagination offset (default 0).

    Returns:
        SearchProductsResult with structured catalog items verified from PostgreSQL.
    """
    db: Session = ctx.deps.db
    from app.services.product_service import ProductService

    # Validation
    if min_price is not None and min_price < 0:
        raise ValueError("min_price cannot be negative.")
    if max_price is not None and max_price < 0:
        raise ValueError("max_price cannot be negative.")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError(f"min_price (₹{min_price:,.2f}) cannot exceed max_price (₹{max_price:,.2f}).")

    safe_limit = max(1, min(limit, 20))
    page_num = max(0, offset // safe_limit) if safe_limit > 0 else 0

    try:
        # 1. Primary PostgreSQL parameterized search via ProductService
        search_res = ProductService.search_products(
            db=db,
            query=query,
            category=category,
            brand=brand,
            min_price=min_price,
            max_price=max_price,
            in_stock=in_stock_only,
            on_sale_only=on_sale_only,
            sort_by=sort_by,
            page=page_num,
            limit=safe_limit,
        )

        matched_products: List[Product] = list(search_res["items"])
        total_found = search_res["total"]

        # 2. Hybrid RAG fallback for conceptual or sparse natural-language queries
        if len(matched_products) < 2 and query and query.strip():
            try:
                from app.rag.service import get_rag_service

                rag_svc = get_rag_service()
                if rag_svc.is_available():
                    rag_result = rag_svc.search_knowledge(
                        query=query.strip(),
                        category=category,
                        top_k=min(safe_limit, 8),
                    )
                    candidate_ids = []
                    for chunk in rag_result.chunks:
                        if chunk.score < 0.48:
                            continue
                        pid = getattr(chunk.metadata, "product_id", None)
                        if pid and pid not in candidate_ids:
                            candidate_ids.append(pid)

                    if candidate_ids:
                        # Authoritative PostgreSQL verification of semantic candidates
                        cand_q = db.query(Product).filter(Product.id.in_(candidate_ids))
                        effective_price = func.coalesce(Product.sale_price, Product.price)
                        if min_price is not None:
                            cand_q = cand_q.filter(effective_price >= min_price)
                        if max_price is not None:
                            cand_q = cand_q.filter(effective_price <= max_price)
                        if in_stock_only:
                            cand_q = cand_q.filter(Product.sizes.any(ProductSize.stock_quantity > 0))
                        if on_sale_only:
                            cand_q = cand_q.filter(
                                and_(Product.sale_price.isnot(None), Product.sale_price < Product.price)
                            )
                        if brand and brand.strip():
                            b_term = f"%{brand.strip()}%"
                            cand_q = cand_q.filter(
                                or_(
                                    Product.product_name.ilike(b_term),
                                    Product.blurb.ilike(b_term),
                                    Product.description.ilike(b_term),
                                )
                            )
                        verified_semantic_products = cand_q.all()
                        existing_ids = {p.id for p in matched_products}
                        for vp in verified_semantic_products:
                            if vp.id not in existing_ids and len(matched_products) < safe_limit:
                                matched_products.append(vp)
                                existing_ids.add(vp.id)
                        total_found = max(total_found, len(matched_products))
            except Exception:
                # Graceful degradation: database search results remain authoritative
                pass

        # 3. Construct structured summaries with factual explanations
        summaries = []
        for p in matched_products:
            eff_price = p.sale_price if (p.sale_price and p.sale_price < p.price) else p.price
            reasons = [f"Priced at ₹{eff_price:,.0f}"]
            if p.sale_price and p.sale_price < p.price:
                pct = int(round((1 - p.sale_price / p.price) * 100))
                reasons.append(f"on sale ({pct}% off)")
            if p.blurb:
                reasons.append(p.blurb)
            reason_str = "; ".join(reasons)
            summaries.append(_map_product_to_summary(p, match_reason=reason_str))

        msg = None
        if not summaries:
            msg = "No products found matching your search criteria."
        else:
            msg = f"Found {total_found} product(s) matching your criteria in the catalog."

        if ctx.deps and getattr(ctx.deps, "collected_products", None) is not None:
            for s in summaries:
                if s.id not in [x.get("id") for x in ctx.deps.collected_products]:
                    ctx.deps.collected_products.append({
                        "id": s.id,
                        "slug": s.slug,
                        "name": s.name,
                        "price": s.price,
                        "sale_price": s.sale_price,
                        "image_url": s.image_url,
                        "product_type": s.category,
                        "in_stock": s.in_stock,
                        "match_reason": s.match_reason,
                    })

        return SearchProductsResult(
            total_found=len(summaries),
            products=summaries,
            message=msg,
        )

    except ValueError:
        raise
    except Exception as e:
        db.rollback()
        raise RuntimeError(f"Catalog search error: {str(e)}") from e


def get_product_details(
    ctx: RunContext[AgentDeps],
    product_identifier: str,
) -> ProductDetailResult:
    """Retrieve complete details for a specific product by its slug or ID.

    Args:
        ctx: Pydantic AI RunContext containing request-scoped AgentDeps.
        product_identifier: Product slug (e.g. 'classic-white-sneakers') or numeric ID (e.g. '5').

    Returns:
        ProductDetailResult with full specifications, variants, stock, and pricing.
    """
    db: Session = ctx.deps.db
    ident = (product_identifier or "").strip()

    if not ident:
        raise ValueError("product_identifier must not be empty.")

    try:
        # 1. Lookup by slug
        product = db.query(Product).filter(Product.slug == ident).first()

        # 2. Lookup by numeric ID if slug lookup missed
        if not product and ident.isdigit():
            product = db.query(Product).filter(Product.id == int(ident)).first()

        if not product:
            return ProductDetailResult(
                found=False,
                message=f"Product with identifier '{ident}' was not found in the ShopMate catalog.",
            )

        categories = [c.name for c in (product.categories or [])]
        sizes = product.sizes or []
        variants = [
            ProductVariantInfo(
                size_id=s.size_id,
                size=s.size,
                stock_quantity=s.stock_quantity,
                in_stock=(s.stock_quantity > 0),
            )
            for s in sizes
        ]
        total_stock = sum(s.stock_quantity for s in sizes)
        in_stock = (total_stock > 0) if sizes else True

        return ProductDetailResult(
            found=True,
            id=product.id,
            slug=product.slug,
            name=product.product_name,
            product_type=product.product_type,
            description=product.description,
            blurb=product.blurb,
            price=product.price,
            sale_price=product.sale_price,
            image_url=product.image_url,
            categories=categories,
            variants=variants,
            total_stock=total_stock,
            in_stock=in_stock,
            specifications=getattr(product, "specifications", None),
            message="Product retrieved successfully.",
        )

    except ValueError:
        raise
    except Exception as e:
        db.rollback()
        raise RuntimeError(f"Error retrieving product details: {str(e)}") from e


def get_product_recommendations(
    ctx: RunContext[AgentDeps],
    user_requirement: Optional[str] = None,
    target_slug: Optional[str] = None,
    category: Optional[str] = None,
    max_budget: Optional[float] = None,
    limit: int = 5,
) -> RecommendationResult:
    """Recommend catalog products grounded in user preferences, budget, or similar items.

    Args:
        ctx: Pydantic AI RunContext containing request-scoped AgentDeps.
        user_requirement: Natural language description of customer needs (e.g. 'casual linen shirt under $80').
        target_slug: Optional product slug to find alternatives or companion products for.
        category: Optional category filter to constrain recommendations.
        max_budget: Optional maximum price threshold (USD).
        limit: Maximum number of recommendations to return (1 to 10, default 5).

    Returns:
        RecommendationResult with curated catalog products and factual rationale.
    """
    db: Session = ctx.deps.db
    req_text = (user_requirement or "").strip()

    if not req_text and not target_slug:
        raise ValueError("Either user_requirement or target_slug must be provided.")
    if max_budget is not None and max_budget < 0:
        raise ValueError("max_budget cannot be negative.")

    safe_limit = max(1, min(limit, 10))

    try:
        recs: List[Product] = []
        rationale_text = ""

        # Case 1: Recommending alternatives to an existing product
        if target_slug and target_slug.strip():
            clean_slug = target_slug.strip()
            target = db.query(Product).filter(Product.slug == clean_slug).first()

            if target:
                query = db.query(Product).filter(Product.id != target.id)
                if target.product_type:
                    query = query.filter(Product.product_type == target.product_type)
                if max_budget is not None:
                    query = query.filter(func.coalesce(Product.sale_price, Product.price) <= max_budget)

                # Order by price closeness to the target item
                target_eff_price = target.sale_price or target.price
                query = query.order_by(
                    func.abs(func.coalesce(Product.sale_price, Product.price) - target_eff_price)
                )
                recs = query.limit(safe_limit).all()
                rationale_text = (
                    f"Recommended alternatives to '{target.product_name}' in the "
                    f"{target.product_type or 'store'} collection with comparable aesthetic and price point."
                )

        # Case 2: Natural-language requirement search
        if not recs:
            filters = []

            # If user specified words, search title/blurb/type
            if req_text:
                terms = [w.strip() for w in req_text.split() if len(w.strip()) > 2]
                if terms:
                    # Match any keyword term
                    keyword_conditions = [
                        or_(
                            Product.product_name.ilike(f"%{t}%"),
                            Product.blurb.ilike(f"%{t}%"),
                            Product.product_type.ilike(f"%{t}%"),
                        )
                        for t in terms[:4]
                    ]
                    filters.append(or_(*keyword_conditions))

            if category and category.strip():
                clean_cat = f"%{category.strip()}%"
                filters.append(
                    or_(
                        Product.product_type.ilike(clean_cat),
                        Product.categories.any(Category.name.ilike(clean_cat)),
                    )
                )

            if max_budget is not None:
                filters.append(func.coalesce(Product.sale_price, Product.price) <= max_budget)

            db_query = db.query(Product)
            if filters:
                db_query = db_query.filter(and_(*filters))

            # Prioritize in-stock and items on sale for optimal recommendation value
            recs = db_query.order_by(Product.sale_price.desc().nullslast(), Product.price.asc()).limit(safe_limit).all()

            # Fallback if specific words had 0 matches: broaden search to category or budget
            if not recs and (category or max_budget is not None):
                fallback_filters = []
                if category and category.strip():
                    fallback_filters.append(Product.product_type.ilike(f"%{category.strip()}%"))
                if max_budget is not None:
                    fallback_filters.append(func.coalesce(Product.sale_price, Product.price) <= max_budget)
                recs = db.query(Product).filter(and_(*fallback_filters)).limit(safe_limit).all()

            budget_note = f" under ${max_budget:.2f}" if max_budget else ""
            cat_note = f" in {category}" if category else ""
            rationale_text = (
                f"Selected from our catalog matching your requirement '{req_text}'{cat_note}{budget_note}."
            )

        summaries = [_map_product_to_summary(p) for p in recs]
        msg = f"Found {len(summaries)} recommendation(s)." if summaries else "No suitable products found matching these requirements."

        if ctx.deps and getattr(ctx.deps, "collected_products", None) is not None:
            for s in summaries:
                if s.id not in [x.get("id") for x in ctx.deps.collected_products]:
                    ctx.deps.collected_products.append({
                        "id": s.id,
                        "slug": s.slug,
                        "name": s.name,
                        "price": s.price,
                        "sale_price": s.sale_price,
                        "image_url": s.image_url,
                        "product_type": s.category,
                        "in_stock": s.in_stock,
                        "match_reason": s.match_reason,
                    })

        return RecommendationResult(
            total_found=len(summaries),
            recommendations=summaries,
            rationale=rationale_text,
            message=msg,
        )

    except ValueError:
        raise
    except Exception as e:
        db.rollback()
        raise RuntimeError(f"Error generating recommendations: {str(e)}") from e


# =====================================================================
# Authenticated Cart Management Tools
# =====================================================================

def get_cart(ctx: RunContext[AgentDeps]) -> AICartResult:
    """Retrieve the current shopping cart for the authenticated user.

    Returns the complete list of items, quantities, size variants, unit prices,
    subtotal, calculated sales tax, and total. Requires an authenticated user session.
    """
    user = ctx.deps.current_user
    if not user:
        return AICartResult(
            success=False,
            message="Authentication required. Please sign in to view and manage your shopping bag.",
        )

    db: Session = ctx.deps.db
    try:
        cart_resp = CartService.get_cart(db, user.uuid)
        summary = _format_cart_summary(cart_resp)
        if summary.total_items == 0:
            msg = "Your shopping bag is currently empty."
        else:
            msg = f"You have {summary.total_items} item(s) in your shopping bag totaling ${summary.total:.2f}."

        return AICartResult(
            success=True,
            cart=summary,
            message=msg,
        )
    except Exception as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=f"Unable to retrieve your shopping bag: {str(e)}",
        )


def add_to_cart(
    ctx: RunContext[AgentDeps],
    product_id: Optional[int] = None,
    product_slug: Optional[str] = None,
    size: Optional[str] = None,
    quantity: int = 1,
) -> AICartResult:
    """Add a product variant to the authenticated user's shopping cart.

    Accepts either `product_id` or `product_slug`.
    If the product has multiple sizes and no size is specified, prompts for clarification
    without guessing. Verifies stock availability and applies authoritative catalog pricing.
    """
    user = ctx.deps.current_user
    if not user:
        return AICartResult(
            success=False,
            message="Authentication required. Please sign in to add items to your shopping bag.",
        )

    if quantity <= 0:
        return AICartResult(
            success=False,
            message="Quantity must be at least 1.",
        )

    db: Session = ctx.deps.db
    try:
        # Resolve product by ID or slug
        product = None
        if product_id is not None:
            product = db.query(Product).filter(Product.id == product_id).first()
        elif product_slug and product_slug.strip():
            product = db.query(Product).filter(Product.slug == product_slug.strip()).first()

        if not product:
            ident = f"ID {product_id}" if product_id is not None else f"slug '{product_slug}'"
            return AICartResult(
                success=False,
                message=f"Product with {ident} was not found in our catalog.",
            )

        # Check available sizes for the product
        product_sizes = db.query(ProductSize).filter(ProductSize.product_id == product.id).all()
        in_stock_sizes = [s for s in product_sizes if s.stock_quantity > 0]

        # Case 1: Entirely out of stock
        if product_sizes and not in_stock_sizes:
            return AICartResult(
                success=False,
                message=f"We apologize, but '{product.product_name}' is currently completely out of stock.",
            )

        # Case 2: Size omitted when multiple sizes exist
        if not size and len(product_sizes) > 1:
            available_size_labels = [s.size for s in in_stock_sizes]
            return AICartResult(
                success=False,
                requires_clarification=True,
                available_sizes=available_size_labels,
                message=(
                    f"'{product.product_name}' comes in multiple sizes: {', '.join(available_size_labels)}. "
                    f"Please specify which size you would like to add."
                ),
            )

        # Build CartItemAdd request
        item_data = CartItemAdd(
            product_id=product.id,
            size=size.strip() if size else None,
            quantity=quantity,
        )

        cart_resp = CartService.add_item_to_cart(db, user.uuid, item_data)
        summary = _format_cart_summary(cart_resp)
        size_note = f" (Size: {size.strip()})" if size else ""
        return AICartResult(
            success=True,
            cart=summary,
            message=f"Added {quantity}x '{product.product_name}'{size_note} to your shopping bag. Bag total: ${summary.total:.2f}.",
        )

    except HTTPException as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=e.detail,
        )
    except Exception as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=f"Unable to add item to your shopping bag: {str(e)}",
        )


def update_cart_item(
    ctx: RunContext[AgentDeps],
    item_id: int,
    quantity: int,
) -> AICartResult:
    """Update the quantity of an existing item in the authenticated user's shopping cart.

    Validates ownership (ensuring users can only alter their own items) and checks available inventory.
    Setting quantity to 0 is rejected; use `remove_from_cart` instead.
    """
    user = ctx.deps.current_user
    if not user:
        return AICartResult(
            success=False,
            message="Authentication required. Please sign in to update your shopping bag.",
        )

    if quantity <= 0:
        return AICartResult(
            success=False,
            message="Quantity must be greater than zero. To remove this item from your bag, please use remove_from_cart.",
        )

    db: Session = ctx.deps.db
    try:
        cart_resp = CartService.update_cart_item_quantity(db, user.uuid, item_id, quantity)
        summary = _format_cart_summary(cart_resp)
        return AICartResult(
            success=True,
            cart=summary,
            message=f"Updated item quantity to {quantity}. Bag total: ${summary.total:.2f}.",
        )
    except HTTPException as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=e.detail,
        )
    except Exception as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=f"Unable to update cart item: {str(e)}",
        )


def remove_from_cart(
    ctx: RunContext[AgentDeps],
    item_id: int,
) -> AICartResult:
    """Remove a specific line item from the authenticated user's shopping cart.

    Enforces ownership check ensuring users can never delete items from another user's cart.
    """
    user = ctx.deps.current_user
    if not user:
        return AICartResult(
            success=False,
            message="Authentication required. Please sign in to modify your shopping bag.",
        )

    db: Session = ctx.deps.db
    try:
        cart_resp = CartService.remove_cart_item(db, user.uuid, item_id)
        summary = _format_cart_summary(cart_resp)
        return AICartResult(
            success=True,
            cart=summary,
            message=f"Item removed from your shopping bag. Bag total: ${summary.total:.2f}.",
        )
    except HTTPException as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=e.detail,
        )
    except Exception as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=f"Unable to remove item from your shopping bag: {str(e)}",
        )


def clear_cart(
    ctx: RunContext[AgentDeps],
    confirm: bool = False,
) -> AICartResult:
    """Clear all items from the authenticated user's shopping cart.

    Requires explicit user confirmation before executing the destructive deletion.
    If `confirm` is False, checks whether items exist and prompts the user to confirm.
    """
    user = ctx.deps.current_user
    if not user:
        return AICartResult(
            success=False,
            message="Authentication required. Please sign in to manage your shopping bag.",
        )

    db: Session = ctx.deps.db
    try:
        current_cart = CartService.get_cart(db, user.uuid)
        if current_cart.total_items == 0:
            return AICartResult(
                success=True,
                cart=_format_cart_summary(current_cart),
                message="Your shopping bag is already empty.",
            )

        if not confirm:
            return AICartResult(
                success=False,
                requires_confirmation=True,
                cart=_format_cart_summary(current_cart),
                message=(
                    f"You have {current_cart.total_items} item(s) in your shopping bag totaling "
                    f"${current_cart.total:.2f}. Are you sure you want to clear your entire bag? "
                    "Please confirm to proceed."
                ),
            )

        # User explicitly confirmed
        cart_resp = CartService.clear_cart(db, user.uuid)
        summary = _format_cart_summary(cart_resp)
        return AICartResult(
            success=True,
            cart=summary,
            message="Your shopping bag has been cleared.",
        )
    except HTTPException as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=e.detail,
        )
    except Exception as e:
        db.rollback()
        return AICartResult(
            success=False,
            message=f"Unable to clear your shopping bag: {str(e)}",
        )


# =====================================================================
# RAG Knowledge Search Tool
# =====================================================================

def search_knowledge_base(
    ctx: RunContext[AgentDeps],
    query: str,
    category: Optional[str] = None,
    top_k: int = 4,
) -> KnowledgeBaseResult:
    """Search the store knowledge base for return policies, refunds, shipping, warranties, FAQs, or semantic product attributes.

    Args:
        ctx: Pydantic AI RunContext containing request-scoped dependencies.
        query: Natural language question (e.g. 'What is the return window?', 'Do you have warranties on leather jackets?', 'How long does shipping take?').
        category: Optional category filter (e.g. 'Returns', 'Shipping', 'Warranty', 'Sizing', 'Product Care').
        top_k: Number of knowledge passages to return (1 to 6, default 4).

    Returns:
        KnowledgeBaseResult with relevant passages and citations.
    """
    clean_query = (query or "").strip()
    if not clean_query:
        return KnowledgeBaseResult(
            query="",
            total_found=0,
            chunks=[],
            has_results=False,
            message="Query cannot be empty.",
        )

    safe_k = max(1, min(top_k, 6))

    try:
        from app.rag.service import get_rag_service

        rag_svc = get_rag_service()
        if not rag_svc.is_available():
            return KnowledgeBaseResult(
                query=clean_query,
                total_found=0,
                chunks=[],
                has_results=False,
                message="Store knowledge base is currently offline or disabled.",
            )

        res = rag_svc.search_knowledge(
            query=clean_query,
            category=category,
            top_k=safe_k,
        )

        chunk_infos = [
            KnowledgeChunkInfo(
                chunk_id=c.chunk_id,
                title=c.metadata.title,
                source=c.metadata.source,
                document_type=c.metadata.document_type.value,
                content=c.content,
                score=c.score,
                citation=c.citation,
                is_verified=c.metadata.is_verified,
                verification_status=c.metadata.verification_status,
            )
            for c in res.chunks
        ]

        return KnowledgeBaseResult(
            query=clean_query,
            total_found=len(chunk_infos),
            chunks=chunk_infos,
            has_results=len(chunk_infos) > 0,
            message=res.message,
        )
    except Exception as e:
        return KnowledgeBaseResult(
            query=clean_query,
            total_found=0,
            chunks=[],
            has_results=False,
            message=f"Error accessing knowledge base: {str(e)}",
        )


# =====================================================================
# Registration Functions
# =====================================================================

def register_product_tools(agent: Agent[AgentDeps, str]) -> None:
    """Register all catalog tools with the provided Pydantic AI agent."""
    agent.tool(search_products)
    agent.tool(get_product_details)
    agent.tool(get_product_recommendations)


def register_cart_tools(agent: Agent[AgentDeps, str]) -> None:
    """Register all authenticated shopping cart tools with the provided Pydantic AI agent."""
    agent.tool(get_cart)
    agent.tool(add_to_cart)
    agent.tool(update_cart_item)
    agent.tool(remove_from_cart)
    agent.tool(clear_cart)


def register_rag_tools(agent: Agent[AgentDeps, str]) -> None:
    """Register RAG knowledge search tool with the provided Pydantic AI agent."""
    agent.tool(search_knowledge_base)


REGISTERED_TOOLS = [
    "search_products",
    "get_product_details",
    "get_product_recommendations",
    "get_cart",
    "add_to_cart",
    "update_cart_item",
    "remove_from_cart",
    "clear_cart",
    "search_knowledge_base",
]
