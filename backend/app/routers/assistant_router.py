import logging
import time
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from pydantic_ai.messages import ModelRequest, ModelResponse, UserPromptPart, TextPart
from pydantic_ai.usage import UsageLimits
from pydantic_ai.exceptions import UsageLimitExceeded

from app.db import get_db
from app.models.sqlalchemy.user import User
from app.services.user_service import UserServices
from app.services.conversation_service import ConversationService
from app.schemas.conversation_schemas import (
    ChatMessageRequest,
    ChatMessageResponse,
    ConversationSummary,
    ConversationDetail,
    ConversationRenameRequest,
    MessageResponse,
)
from app.ai.deps import AgentDeps
from app.ai.agent import get_agent, AIConfigurationError
from app.ai.guardrails import sanitize_user_input, format_user_prompt, detect_prompt_injection
from app.ai.rate_limiter import enforce_chat_rate_limit
from app.ai.observability import log_ai_request_metrics
from app import config

logger = logging.getLogger("shopmate.ai.chat")

assistant_router = APIRouter(prefix="/assistant", tags=["AI Assistant"])


def get_assistant_agent():
    """Dependency provider for the ShopMate AI Agent.
    
    Can be overridden in test environments using app.dependency_overrides.
    """
    try:
        return get_agent()
    except AIConfigurationError:
        return None


@assistant_router.post(
    "/chat",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit a message to the AI Shopping Assistant",
)
async def chat_with_assistant(
    request: ChatMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
    agent=Depends(get_assistant_agent),
):
    """Interact with the personal shopping assistant.

    Persists user message and assistant turn across conversations. Context is maintained
    using the configured history window.
    """
    # 1. Rate Limiting enforcement
    enforce_chat_rate_limit(str(current_user.uuid))

    req_id = str(uuid.uuid4())
    start_time = time.time()

    # 2. Input sanitization & security checks
    raw_message = request.message or ""
    clean_message = sanitize_user_input(raw_message)
    if not clean_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty or contain only whitespace.",
        )
    if len(clean_message) > config.AI_CHAT_MAX_MESSAGE_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Message exceeds maximum allowed length of {config.AI_CHAT_MAX_MESSAGE_LENGTH} characters.",
        )

    # Detect prompt injection pattern for observability
    is_suspicious, injection_tags = detect_prompt_injection(clean_message)

    # 3. Check agent availability
    if agent is None:
        log_ai_request_metrics(
            request_id=req_id,
            conversation_id=str(request.conversation_id) if request.conversation_id else None,
            user_id=str(current_user.uuid),
            model=config.AI_MODEL_NAME,
            duration_ms=(time.time() - start_time) * 1000,
            status="error",
            error_category="configuration_unavailable",
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is temporarily unavailable due to system configuration.",
        )

    # 4. Resolve or create conversation
    if request.conversation_id:
        conversation = ConversationService.get_conversation(
            db,
            user_uuid=current_user.uuid,
            conversation_id=request.conversation_id,
        )
    else:
        # Auto-generate title from first line of user query
        first_line = clean_message.split("\n")[0].strip()
        auto_title = (first_line[:60] + "...") if len(first_line) > 60 else first_line
        conversation = ConversationService.create_conversation(
            db,
            user_uuid=current_user.uuid,
            title=auto_title,
        )

    # 5. Retrieve prior conversation history for agent context
    prior_messages = ConversationService.get_recent_history_for_agent(
        db,
        conversation_id=conversation.id,
        limit=config.AI_CHAT_HISTORY_LIMIT,
    )

    history_payload = []
    for m in prior_messages:
        if m.role == "user":
            history_payload.append(ModelRequest(parts=[UserPromptPart(content=m.content)]))
        elif m.role == "assistant":
            history_payload.append(ModelResponse(parts=[TextPart(content=m.content)]))

    # 6. Save raw sanitized user message to database BEFORE executing LLM turn
    metadata_payload = {"injection_detected": is_suspicious, "tags": injection_tags} if is_suspicious else None
    ConversationService.save_message(
        db,
        conversation_id=conversation.id,
        role="user",
        content=clean_message,
        metadata=metadata_payload,
    )

    # 7. Execute agent run with authenticated context & UsageLimits
    deps = AgentDeps(
        db=db,
        current_user=current_user,
        session_id=str(conversation.id),
        collected_products=[],
    )

    usage_limits = UsageLimits(
        tool_calls_limit=config.AI_MAX_TOOL_CALLS,
        request_limit=config.AI_MAX_REQUEST_CALLS,
    )

    prompt_to_agent = format_user_prompt(clean_message)

    try:
        run_result = await agent.run(
            prompt_to_agent,
            deps=deps,
            message_history=history_payload,
            usage_limits=usage_limits,
        )
        assistant_content = run_result.output
        duration_ms = (time.time() - start_time) * 1000

        # Log observability turn
        token_usage = {}
        if hasattr(run_result, "usage") and run_result.usage:
            u = run_result.usage
            token_usage = {
                "request_tokens": getattr(u, "request_tokens", None) or getattr(u, "input_tokens", 0) or 0,
                "response_tokens": getattr(u, "response_tokens", None) or getattr(u, "output_tokens", 0) or 0,
                "total_tokens": getattr(u, "total_tokens", 0) or 0,
            }

        log_ai_request_metrics(
            request_id=req_id,
            conversation_id=str(conversation.id),
            user_id=str(current_user.uuid),
            model=getattr(getattr(agent, "model", None), "model_name", config.AI_MODEL_NAME),
            duration_ms=duration_ms,
            status="success",
            tokens_usage=token_usage,
        )

    except UsageLimitExceeded as e:
        logger.warning(f"AI Assistant reached usage limits: {e}")
        log_ai_request_metrics(
            request_id=req_id,
            conversation_id=str(conversation.id),
            user_id=str(current_user.uuid),
            model=config.AI_MODEL_NAME,
            duration_ms=(time.time() - start_time) * 1000,
            status="error",
            error_category="usage_limit_exceeded",
            error_message=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The shopping assistant reached its maximum tool iteration limit for this inquiry. Please simplify your query.",
        )
    except AIConfigurationError as e:
        logger.error(f"AI configuration error: {str(e)}")
        log_ai_request_metrics(
            request_id=req_id,
            conversation_id=str(conversation.id),
            user_id=str(current_user.uuid),
            model=config.AI_MODEL_NAME,
            duration_ms=(time.time() - start_time) * 1000,
            status="error",
            error_category="configuration_error",
            error_message=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI assistant is temporarily unavailable due to system configuration.",
        )
    except Exception as e:
        logger.error(f"Error during agent execution: {str(e)}")
        log_ai_request_metrics(
            request_id=req_id,
            conversation_id=str(conversation.id),
            user_id=str(current_user.uuid),
            model=config.AI_MODEL_NAME,
            duration_ms=(time.time() - start_time) * 1000,
            status="error",
            error_category="execution_failure",
            error_message=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI shopping assistant encountered an unexpected error. Please try again.",
        )

    # 8. Save assistant response to database
    assistant_metadata = {}
    if getattr(deps, "collected_products", None):
        assistant_metadata["products"] = deps.collected_products[:5]

    assistant_msg = ConversationService.save_message(
        db,
        conversation_id=conversation.id,
        role="assistant",
        content=assistant_content,
        metadata=assistant_metadata or None,
    )

    return ChatMessageResponse(
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        role="assistant",
        content=assistant_msg.content,
        created_at=assistant_msg.created_at,
        metadata=assistant_msg.message_metadata,
    )


@assistant_router.get(
    "/conversations",
    response_model=List[ConversationSummary],
    summary="List all conversations for the authenticated user",
)
def list_conversations(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Retrieve all conversations belonging to the authenticated customer."""
    conversations = ConversationService.get_user_conversations(
        db,
        user_uuid=current_user.uuid,
        limit=limit,
        offset=offset,
    )

    summaries = []
    for conv in conversations:
        msg_count = len(conv.messages) if conv.messages else 0
        last_msg = conv.messages[-1].content[:60] if conv.messages else None
        summaries.append(
            ConversationSummary(
                id=conv.id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                message_count=msg_count,
                last_message_preview=last_msg,
            )
        )
    return summaries


@assistant_router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
    summary="Get conversation details and full message history",
)
def get_conversation_detail(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Retrieve full message history for a conversation owned by the authenticated customer."""
    conv = ConversationService.get_conversation(
        db,
        user_uuid=current_user.uuid,
        conversation_id=conversation_id,
    )

    messages = [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            created_at=m.created_at,
            metadata=m.message_metadata,
        )
        for m in conv.messages
    ]

    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages,
    )


@assistant_router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationSummary,
    summary="Rename an owned conversation",
)
def rename_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationRenameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Rename a conversation thread belonging to the authenticated customer."""
    conv = ConversationService.rename_conversation(
        db,
        user_uuid=current_user.uuid,
        conversation_id=conversation_id,
        title=payload.title,
    )
    return ConversationSummary(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages) if conv.messages else 0,
        last_message_preview=conv.messages[-1].content[:60] if conv.messages else None,
    )


@assistant_router.delete(
    "/conversations/{conversation_id}",
    summary="Delete an owned conversation",
)
def delete_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Safely delete an owned conversation thread and all its messages."""
    ConversationService.delete_conversation(
        db,
        user_uuid=current_user.uuid,
        conversation_id=conversation_id,
    )
    return {"success": True, "message": "Conversation deleted successfully."}
