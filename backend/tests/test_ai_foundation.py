import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.app import app
from app import config
from app.ai.deps import AgentDeps
from app.ai.prompts import SHOPMATE_SYSTEM_PROMPT
from app.ai.agent import (
    AIConfigurationError,
    get_groq_provider,
    get_groq_model,
    create_shopmate_agent,
    get_agent,
)
from pydantic_ai.models.test import TestModel


def test_agent_initialization_with_valid_configuration():
    """Verify that the AI agent initializes properly with a valid model and API key."""
    agent = get_agent(api_key="gsk_mock_valid_api_key_1234567890")
    assert agent is not None
    assert agent.model is not None
    assert agent.model.model_name == config.AI_MODEL_NAME
    assert agent.deps_type == AgentDeps
    assert "ShopMate AI Shopping Assistant" in agent._system_prompts[0]


def test_missing_api_key_handling():
    """Verify that invoking the AI model without an API key raises AIConfigurationError."""
    with patch("app.config.GROQ_API_KEY", ""):
        with pytest.raises(AIConfigurationError) as exc_info:
            get_groq_provider(api_key="")
        assert "GROQ_API_KEY is not configured" in str(exc_info.value)

        with pytest.raises(AIConfigurationError) as exc_info:
            get_agent(api_key="")
        assert "GROQ_API_KEY is not configured" in str(exc_info.value)


def test_invalid_model_configuration():
    """Verify that an empty or whitespace-only model name raises AIConfigurationError."""
    with pytest.raises(AIConfigurationError) as exc_info:
        get_groq_model(api_key="gsk_mock_valid_key", model_name="   ")
    assert "AI_MODEL_NAME must be a non-empty string" in str(exc_info.value)


def test_application_startup_without_api_key():
    """Verify that the FastAPI application starts cleanly even if GROQ_API_KEY is unset."""
    with patch("app.config.GROQ_API_KEY", ""):
        client = TestClient(app)
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello, world!"}


def test_agent_configuration_and_prompt_loading():
    """Verify that agent settings and security prompt guardrails are loaded correctly."""
    custom_prompt = "You are a specialized test assistant."
    agent = create_shopmate_agent(system_prompt=custom_prompt, timeout=15.0, max_tokens=512)
    
    assert agent.deps_type == AgentDeps
    assert agent.model_settings.get("timeout") == 15.0
    assert agent.model_settings.get("max_tokens") == 512
    assert agent._system_prompts[0] == custom_prompt

    # Default system prompt checks
    default_agent = create_shopmate_agent()
    assert SHOPMATE_SYSTEM_PROMPT in default_agent._system_prompts[0]
    assert "NEVER fabricate product titles, prices" in default_agent._system_prompts[0]
    assert "NEVER execute checkout" in default_agent._system_prompts[0]


@pytest.mark.anyio
async def test_mocked_agent_execution_with_test_model():
    """Verify that the agent runs asynchronously and interacts with AgentDeps using TestModel."""
    mock_db = MagicMock()
    mock_user = MagicMock()
    mock_user.email = "testclient@example.com"
    deps = AgentDeps(db=mock_db, current_user=mock_user, session_id="test-session-123")

    test_model = TestModel(call_tools=[], custom_output_text="Here are the cashmere sweaters in our atelier collection.")
    agent = create_shopmate_agent(model=test_model)

    result = await agent.run("Show me cashmere sweaters", deps=deps)
    assert result.output == "Here are the cashmere sweaters in our atelier collection."
    assert deps.current_user.email == "testclient@example.com"


def test_api_key_not_exposed_in_string_or_repr():
    """Verify that secret keys do not leak in str() or repr() representations."""
    secret_key = "gsk_super_secret_private_key_xyz_999"
    provider = get_groq_provider(api_key=secret_key)
    model = get_groq_model(api_key=secret_key)

    # Provider and model string representations must not expose the raw secret
    assert secret_key not in str(model)
    assert secret_key not in repr(model)
    assert secret_key not in str(provider)
    assert secret_key not in repr(provider)
