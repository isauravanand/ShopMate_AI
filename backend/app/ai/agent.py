import logging
from typing import Optional
from pydantic_ai import Agent
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.providers.groq import GroqProvider
from pydantic_ai.settings import ModelSettings

from app.ai.deps import AgentDeps
from app.ai.prompts import SHOPMATE_SYSTEM_PROMPT
from app.ai.tools import register_product_tools, register_cart_tools, register_rag_tools
from app import config

logger = logging.getLogger("shopmate.ai")


class AIConfigurationError(RuntimeError):
    """Raised when the AI agent subsystem is invoked without required credentials or configuration."""
    pass


def get_groq_provider(api_key: Optional[str] = None) -> GroqProvider:
    """Initialize a GroqProvider while ensuring API keys are validated and never leaked in logs."""
    key = (api_key if api_key is not None else config.GROQ_API_KEY).strip()
    if not key:
        raise AIConfigurationError(
            "GROQ_API_KEY is not configured. Please set the GROQ_API_KEY environment variable "
            "to enable the AI shopping assistant."
        )
    return GroqProvider(api_key=key)


def get_groq_model(
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
) -> GroqModel:
    """Build a GroqModel instance for the Pydantic AI agent.
    
    Validates model name and API key presence without logging secret credentials.
    """
    m_name = (model_name if model_name is not None else config.AI_MODEL_NAME).strip()
    if not m_name:
        raise AIConfigurationError("AI_MODEL_NAME must be a non-empty string.")

    provider = get_groq_provider(api_key=api_key)
    return GroqModel(m_name, provider=provider)


def create_shopmate_agent(
    model: Optional[GroqModel] = None,
    system_prompt: Optional[str] = None,
    timeout: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> Agent[AgentDeps, str]:
    """Factory creating a Pydantic AI Agent instance configured with ShopMate dependencies and prompts.
    
    If model is None, the agent can be initialized without an active Groq connection
    (allowing the application to start cleanly even if GROQ_API_KEY is unset).
    """
    settings = ModelSettings(
        timeout=timeout if timeout is not None else config.AI_REQUEST_TIMEOUT,
        max_tokens=max_tokens if max_tokens is not None else config.AI_MAX_TOKENS,
    )
    
    agent = Agent[AgentDeps, str](
        model=model,
        deps_type=AgentDeps,
        system_prompt=system_prompt or SHOPMATE_SYSTEM_PROMPT,
        model_settings=settings,
    )
    register_product_tools(agent)
    register_cart_tools(agent)
    register_rag_tools(agent)
    return agent


def get_agent(api_key: Optional[str] = None) -> Agent[AgentDeps, str]:
    """Retrieve an initialized ShopMate Agent backed by the configured Groq model.
    
    Fails gracefully with AIConfigurationError if GROQ_API_KEY is missing.
    """
    model = get_groq_model(api_key=api_key)
    return create_shopmate_agent(model=model)
