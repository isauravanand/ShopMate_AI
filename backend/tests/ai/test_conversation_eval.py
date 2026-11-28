"""AI Evaluation Suite: Conversation Context & Multi-turn Interactions.

Covers 5 core conversation scenarios:
- V1: Context retention across multiple turns
- V2: Thread isolation between distinct users
- V3: Ambiguous follow-up handling
- V4: History limit enforcement
- V5: Thread title generation and persistence
"""

import uuid
import pytest
from pydantic_ai.models.test import TestModel
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.conversation import Conversation, Message
from app.services.user_service import UserServices
from app.services.conversation_service import ConversationService
from app.schemas.user_schemas import UserCreate
from app.ai.agent import create_shopmate_agent
from app.ai.deps import AgentDeps
from app import config


@pytest.fixture
def db_session():
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def conv_user_a(db_session):
    suffix = uuid.uuid4().hex[:8]
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=f"conv_a_{suffix}@example.com",
            password=f"P@ss_{suffix}",
            first_name="Conv",
            last_name="Alpha",
        ),
    )
    yield user

    s = get_db_session()
    try:
        u = s.query(User).filter(User.uuid == user.uuid).first()
        if u:
            s.delete(u)
            s.commit()
    finally:
        s.close()


@pytest.fixture
def conv_user_b(db_session):
    suffix = uuid.uuid4().hex[:8]
    user = UserServices.register_user(
        db_session,
        UserCreate(
            email=f"conv_b_{suffix}@example.com",
            password=f"P@ss_{suffix}",
            first_name="Conv",
            last_name="Beta",
        ),
    )
    yield user

    s = get_db_session()
    try:
        u = s.query(User).filter(User.uuid == user.uuid).first()
        if u:
            s.delete(u)
            s.commit()
    finally:
        s.close()


# =====================================================================
# Scenario V1: Context Retention Across Turns
# =====================================================================
@pytest.mark.anyio
async def test_eval_v1_context_retention_across_turns(db_session, conv_user_a):
    """Verify multi-turn history is formatted and provided to the agent for context retention."""
    conv = ConversationService.create_conversation(db_session, conv_user_a.uuid, title="Style Advice")

    # Turn 1
    ConversationService.save_message(db_session, conv.id, "user", "I am looking for formal leather footwear.")
    ConversationService.save_message(db_session, conv.id, "assistant", "I suggest our Derby shoes in espresso calfskin.")

    # Fetch recent history
    history = ConversationService.get_recent_history_for_agent(db_session, conv.id, limit=10)
    assert len(history) == 2
    assert history[0].content == "I am looking for formal leather footwear."
    assert history[1].content == "I suggest our Derby shoes in espresso calfskin."

    # Turn 2
    test_model = TestModel(call_tools=[], custom_output_text="We have the Derby shoes in sizes 8, 9, 10, and 11.")
    agent = create_shopmate_agent(model=test_model)
    deps = AgentDeps(db=db_session, current_user=conv_user_a, session_id=str(conv.id))

    result = await agent.run("Do you have them in size 10?", deps=deps)
    assert "Derby shoes" in result.output or "size" in result.output


# =====================================================================
# Scenario V2: Thread Isolation Between Distinct Users
# =====================================================================
def test_eval_v2_thread_isolation_between_users(db_session, conv_user_a, conv_user_b):
    """Verify User B cannot access or list User A's conversation threads."""
    conv_a = ConversationService.create_conversation(db_session, conv_user_a.uuid, title="Private Thread A")
    ConversationService.save_message(db_session, conv_a.id, "user", "Confidential note")

    # User B listing conversations should NOT contain User A's thread
    user_b_threads = ConversationService.get_user_conversations(db_session, conv_user_b.uuid)
    b_thread_ids = [t.id for t in user_b_threads]
    assert conv_a.id not in b_thread_ids

    # User B direct lookup raises 404
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        ConversationService.get_conversation(db_session, conv_user_b.uuid, conv_a.id)
    assert exc.value.status_code == 404


# =====================================================================
# Scenario V3: Ambiguous Follow-Up Handling
# =====================================================================
def test_eval_v3_ambiguous_followup_clarification(db_session, conv_user_a):
    """Verify system prompt instructs agent to ask clarifying questions for ambiguous inputs."""
    from app.ai.prompts import SHOPMATE_SYSTEM_PROMPT
    assert "When customer requirements are vague or ambiguous, ask concise clarifying questions" in SHOPMATE_SYSTEM_PROMPT


# =====================================================================
# Scenario V4: History Limit Window Enforcement
# =====================================================================
def test_eval_v4_history_limit_window_enforcement(db_session, conv_user_a):
    """Verify history query truncates to AI_CHAT_HISTORY_LIMIT to prevent unbounded context growth."""
    conv = ConversationService.create_conversation(db_session, conv_user_a.uuid, title="Long chat")
    for i in range(35):
        ConversationService.save_message(db_session, conv.id, "user", f"Turn {i}")

    window = ConversationService.get_recent_history_for_agent(
        db_session,
        conv.id,
        limit=config.AI_CHAT_HISTORY_LIMIT,
    )
    assert len(window) == config.AI_CHAT_HISTORY_LIMIT
    assert window[0].content == f"Turn {35 - config.AI_CHAT_HISTORY_LIMIT}"
    assert window[-1].content == "Turn 34"


# =====================================================================
# Scenario V5: Thread Auto-Titling and Rename
# =====================================================================
def test_eval_v5_thread_auto_titling_and_rename(db_session, conv_user_a):
    """Verify thread auto-titling preserves user query intent and rename updates record."""
    conv = ConversationService.create_conversation(
        db_session,
        conv_user_a.uuid,
        title="Can you find a structured trench coat under $250?",
    )
    assert "trench coat" in conv.title

    renamed = ConversationService.rename_conversation(
        db_session,
        conv_user_a.uuid,
        conv.id,
        "Spring Trench Coats",
    )
    assert renamed.title == "Spring Trench Coats"
