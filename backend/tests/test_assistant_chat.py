import uuid
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.models.sqlalchemy.conversation import Conversation, Message
from app.routers.assistant_router import get_assistant_agent
from app.services.conversation_service import ConversationService
from app.ai.deps import AgentDeps
from app.ai.agent import create_shopmate_agent, AIConfigurationError
from app import config


@pytest.fixture
def client():
    return TestClient(app)


def create_authenticated_user(client, prefix: str):
    """Helper to create and authenticate a test user, returning auth headers and user uuid."""
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    password = f"TestPass!_{suffix}"

    reg_resp = client.post(
        "/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Chat",
            "last_name": "Tester",
        },
    )
    assert reg_resp.status_code == 201
    user_info = reg_resp.json()
    user_uuid = user_info.get("uuid") or user_info.get("id")

    login_resp = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    return {
        "email": email,
        "uuid": uuid.UUID(str(user_uuid)),
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def cleanup_chat_user(user_uuid: uuid.UUID):
    """Teardown helper to remove test user and cascaded conversations."""
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.uuid == user_uuid).first()
        if user:
            db.delete(user)
            db.commit()
    finally:
        db.close()


@pytest.fixture
def user_a(client):
    user = create_authenticated_user(client, "chat_user_a")
    yield user
    cleanup_chat_user(user["uuid"])


@pytest.fixture
def user_b(client):
    user = create_authenticated_user(client, "chat_user_b")
    yield user
    cleanup_chat_user(user["uuid"])


@pytest.fixture(autouse=True)
def mock_agent_override():
    """Provides a TestModel-backed ShopMate Agent injected into the assistant router."""
    test_model = TestModel(call_tools=[], custom_output_text="I am your ShopMate AI concierge. How may I assist you?")
    agent = create_shopmate_agent(model=test_model)

    app.dependency_overrides[get_assistant_agent] = lambda: agent
    yield agent
    app.dependency_overrides.pop(get_assistant_agent, None)


# =====================================================================
# 1. Conversation Creation & Chat Endpoints
# =====================================================================

def test_chat_creates_new_conversation_when_id_is_none(client, user_a, mock_agent_override):
    """Verify sending a message without conversation_id creates a new thread and auto-titles it."""
    resp = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "I am looking for an elegant evening jacket"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "conversation_id" in data
    assert data["role"] == "assistant"
    assert "ShopMate AI concierge" in data["content"]
    conv_id = data["conversation_id"]

    # Verify conversation and messages exist in DB
    db: Session = get_db_session()
    try:
        conv = db.query(Conversation).filter(Conversation.id == uuid.UUID(conv_id)).first()
        assert conv is not None
        assert conv.user_id == user_a["uuid"]
        assert "elegant evening jacket" in conv.title

        messages = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.created_at.asc()).all()
        assert len(messages) == 2
        assert messages[0].role == "user"
        assert messages[0].content == "I am looking for an elegant evening jacket"
        assert messages[1].role == "assistant"
        assert messages[1].content == data["content"]
    finally:
        db.close()


def test_continue_existing_conversation(client, user_a, mock_agent_override):
    """Verify sending a subsequent message with an existing conversation_id appends to the thread."""
    # First turn
    resp1 = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "Show me cashmere scarves"},
    )
    assert resp1.status_code == 200
    conv_id = resp1.json()["conversation_id"]

    # Second turn continuing same conversation
    resp2 = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={
            "conversation_id": conv_id,
            "message": "Do you have any in navy blue?",
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["conversation_id"] == conv_id

    # Verify 4 messages in DB (user -> assistant -> user -> assistant)
    db: Session = get_db_session()
    try:
        messages = db.query(Message).filter(Message.conversation_id == uuid.UUID(conv_id)).order_by(Message.created_at.asc()).all()
        assert len(messages) == 4
        assert [m.role for m in messages] == ["user", "assistant", "user", "assistant"]
        assert messages[2].content == "Do you have any in navy blue?"
    finally:
        db.close()


def test_loading_conversation_history_endpoint(client, user_a, mock_agent_override):
    """Verify GET /api/assistant/conversations/{id} returns full message history in order."""
    chat_resp = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "What is the return policy?"},
    )
    conv_id = chat_resp.json()["conversation_id"]

    detail_resp = client.get(
        f"/api/assistant/conversations/{conv_id}",
        headers=user_a["headers"],
    )
    assert detail_resp.status_code == 200
    data = detail_resp.json()
    assert data["id"] == conv_id
    assert len(data["messages"]) == 2
    assert data["messages"][0]["role"] == "user"
    assert data["messages"][0]["content"] == "What is the return policy?"
    assert data["messages"][1]["role"] == "assistant"


# =====================================================================
# 2. History Limit & Context Window Tests
# =====================================================================

def test_history_limit_enforced_in_agent_context(client, user_a):
    """Verify that agent run receives at most AI_CHAT_HISTORY_LIMIT messages."""
    db: Session = get_db_session()
    try:
        conv = ConversationService.create_conversation(db, user_a["uuid"], title="Long thread")
        # Pre-seed 30 messages
        for i in range(30):
            role = "user" if i % 2 == 0 else "assistant"
            ConversationService.save_message(db, conv.id, role=role, content=f"Message {i}")

        recent = ConversationService.get_recent_history_for_agent(db, conv.id, limit=6)
        assert len(recent) == 6
        # Verify chronological order (most recent 6, ascending)
        assert recent[0].content == "Message 24"
        assert recent[-1].content == "Message 29"
    finally:
        db.close()


# =====================================================================
# 3. Ownership & Cross-User Security (IDOR Protection)
# =====================================================================

def test_list_conversations_returns_only_authenticated_user_threads(client, user_a, user_b, mock_agent_override):
    """Verify user can only view their own conversations."""
    # User A creates a conversation
    client.post("/api/assistant/chat", headers=user_a["headers"], json={"message": "User A conversation"})
    # User B creates a conversation
    client.post("/api/assistant/chat", headers=user_b["headers"], json={"message": "User B conversation"})

    # User A lists conversations
    resp_a = client.get("/api/assistant/conversations", headers=user_a["headers"])
    assert resp_a.status_code == 200
    convs_a = resp_a.json()
    assert all("User A" in c["title"] for c in convs_a)

    # User B lists conversations
    resp_b = client.get("/api/assistant/conversations", headers=user_b["headers"])
    assert resp_b.status_code == 200
    convs_b = resp_b.json()
    assert all("User B" in c["title"] for c in convs_b)


def test_user_cannot_access_or_continue_another_users_conversation(client, user_a, user_b, mock_agent_override):
    """Verify User B receives 404 when attempting to access or post to User A's conversation."""
    resp_a = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "User A secret notes"},
    )
    conv_a_id = resp_a.json()["conversation_id"]

    # User B tries to fetch User A's conversation details
    detail_resp = client.get(
        f"/api/assistant/conversations/{conv_a_id}",
        headers=user_b["headers"],
    )
    assert detail_resp.status_code == 404
    assert detail_resp.json()["detail"] == "Conversation not found"

    # User B tries to send a message to User A's conversation
    chat_resp = client.post(
        "/api/assistant/chat",
        headers=user_b["headers"],
        json={"conversation_id": conv_a_id, "message": "Attempting cross-user hijack"},
    )
    assert chat_resp.status_code == 404
    assert chat_resp.json()["detail"] == "Conversation not found"


# =====================================================================
# 4. Conversation Management (Rename & Delete)
# =====================================================================

def test_rename_conversation_success_and_validation(client, user_a, mock_agent_override):
    """Verify user can rename their conversation and empty titles are rejected."""
    init_resp = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "Initial message"},
    )
    conv_id = init_resp.json()["conversation_id"]

    # Valid rename
    rename_resp = client.patch(
        f"/api/assistant/conversations/{conv_id}",
        headers=user_a["headers"],
        json={"title": "Updated Luxury Wishlist"},
    )
    assert rename_resp.status_code == 200
    assert rename_resp.json()["title"] == "Updated Luxury Wishlist"

    # Reject whitespace-only rename
    invalid_resp = client.patch(
        f"/api/assistant/conversations/{conv_id}",
        headers=user_a["headers"],
        json={"title": "   "},
    )
    assert invalid_resp.status_code in (400, 422)


def test_delete_conversation_cascades_messages(client, user_a, mock_agent_override):
    """Verify deleting a conversation safely cascades and deletes all associated messages."""
    init_resp = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "Delete this thread later"},
    )
    conv_id = init_resp.json()["conversation_id"]

    del_resp = client.delete(
        f"/api/assistant/conversations/{conv_id}",
        headers=user_a["headers"],
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["success"] is True

    # Subsequent GET returns 404
    get_resp = client.get(
        f"/api/assistant/conversations/{conv_id}",
        headers=user_a["headers"],
    )
    assert get_resp.status_code == 404

    # Direct database check: messages are removed
    db: Session = get_db_session()
    try:
        count = db.query(Message).filter(Message.conversation_id == uuid.UUID(conv_id)).count()
        assert count == 0
    finally:
        db.close()


# =====================================================================
# 5. Input Validation (Empty, Whitespace, Max Length)
# =====================================================================

def test_chat_empty_or_whitespace_message_rejected(client, user_a):
    """Verify empty or whitespace-only messages are rejected with 400 or 422."""
    resp1 = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": ""},
    )
    assert resp1.status_code in (400, 422)

    resp2 = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": "   \n\t  "},
    )
    assert resp2.status_code in (400, 422)


def test_chat_excessive_message_length_rejected(client, user_a):
    """Verify messages exceeding AI_CHAT_MAX_MESSAGE_LENGTH are rejected."""
    long_msg = "A" * (config.AI_CHAT_MAX_MESSAGE_LENGTH + 50)
    resp = client.post(
        "/api/assistant/chat",
        headers=user_a["headers"],
        json={"message": long_msg},
    )
    assert resp.status_code in (400, 422)
    assert "exceeds maximum" in resp.text.lower() or "string_too_long" in resp.text.lower()


# =====================================================================
# 6. Groq / Agent Error Handling & Message Preservation
# =====================================================================

def test_groq_failure_preserves_user_message_and_returns_502(client, user_a):
    """Verify that when the LLM provider fails, the user's message is preserved in DB and 502 returned."""
    mock_failing_agent = MagicMock()
    mock_failing_agent.run.side_effect = RuntimeError("Groq rate limit exceeded: 429 Too Many Requests")

    app.dependency_overrides[get_assistant_agent] = lambda: mock_failing_agent
    try:
        resp = client.post(
            "/api/assistant/chat",
            headers=user_a["headers"],
            json={"message": "Show me watches"},
        )
        assert resp.status_code == 502
        assert "unexpected error" in resp.json()["detail"].lower()
        # Verify no secret or internal traceback leaked
        assert "429" not in resp.text
        assert "Traceback" not in resp.text

        # Verify the user message WAS saved in PostgreSQL
        db: Session = get_db_session()
        try:
            saved_msg = db.query(Message).filter(Message.content == "Show me watches").first()
            assert saved_msg is not None
            assert saved_msg.role == "user"
            # Verify NO assistant message was hallucinated / saved
            assistant_count = db.query(Message).filter(
                Message.conversation_id == saved_msg.conversation_id,
                Message.role == "assistant",
            ).count()
            assert assistant_count == 0
        finally:
            db.close()
    finally:
        app.dependency_overrides.pop(get_assistant_agent, None)


# =====================================================================
# 7. Unauthenticated Rejection & Database Rollback
# =====================================================================

def test_chat_requires_authentication(client):
    """Verify unauthenticated requests are rejected with 401."""
    resp = client.post(
        "/api/assistant/chat",
        json={"message": "Hello without auth"},
    )
    assert resp.status_code == 401

    list_resp = client.get("/api/assistant/conversations")
    assert list_resp.status_code == 401


def test_conversation_service_rollback_on_failure(user_a):
    """Verify that a database failure in conversation creation triggers a clean rollback."""
    mock_db = MagicMock()
    mock_db.commit.side_effect = Exception("DB commit error")

    with pytest.raises(Exception, match="DB commit error"):
        ConversationService.create_conversation(mock_db, user_a["uuid"], title="Rollback thread")

    mock_db.rollback.assert_called_once()


def test_save_message_rollback_on_failure():
    """Verify that a database failure in saving a message triggers a clean rollback."""
    mock_db = MagicMock()
    mock_db.commit.side_effect = Exception("DB message save error")

    with pytest.raises(Exception, match="DB message save error"):
        ConversationService.save_message(mock_db, uuid.uuid4(), role="user", content="Will fail")

    mock_db.rollback.assert_called_once()

