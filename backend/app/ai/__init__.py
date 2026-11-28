"""ShopMate AI Module Foundation.

Provides the Pydantic AI agent, dependency context, prompts, catalog tools, and cart tools.
"""

from app.ai.deps import AgentDeps
from app.ai.prompts import SHOPMATE_SYSTEM_PROMPT
from app.ai.tools import (
    search_products,
    get_product_details,
    get_product_recommendations,
    register_product_tools,
    get_cart,
    add_to_cart,
    update_cart_item,
    remove_from_cart,
    clear_cart,
    register_cart_tools,
    ProductSummary,
    ProductDetailResult,
    SearchProductsResult,
    RecommendationResult,
    AICartItemInfo,
    AICartSummary,
    AICartResult,
    REGISTERED_TOOLS,
)
from app.ai.agent import (
    AIConfigurationError,
    get_groq_provider,
    get_groq_model,
    create_shopmate_agent,
    get_agent,
)

__all__ = [
    "AgentDeps",
    "SHOPMATE_SYSTEM_PROMPT",
    "AIConfigurationError",
    "get_groq_provider",
    "get_groq_model",
    "create_shopmate_agent",
    "get_agent",
    "search_products",
    "get_product_details",
    "get_product_recommendations",
    "register_product_tools",
    "get_cart",
    "add_to_cart",
    "update_cart_item",
    "remove_from_cart",
    "clear_cart",
    "register_cart_tools",
    "ProductSummary",
    "ProductDetailResult",
    "SearchProductsResult",
    "RecommendationResult",
    "AICartItemInfo",
    "AICartSummary",
    "AICartResult",
    "REGISTERED_TOOLS",
]
