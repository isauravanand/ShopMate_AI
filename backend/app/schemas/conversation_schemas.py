import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ChatMessageRequest(BaseModel):
    """Payload for submitting a user message to the AI assistant."""
    conversation_id: Optional[uuid.UUID] = Field(
        None,
        description="Existing conversation UUID, or null to start a new conversation",
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="User shopping inquiry or command",
    )


class MessageResponse(BaseModel):
    """Representation of an individual message in a conversation thread."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str = Field(..., description="Message author role: 'user' or 'assistant'")
    content: str
    created_at: datetime
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        alias="message_metadata",
        description="Safe structured metadata associated with this turn",
    )


class ChatMessageResponse(BaseModel):
    """Response returned immediately after assistant processes a turn."""
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    role: str = "assistant"
    content: str
    created_at: datetime
    metadata: Optional[Dict[str, Any]] = None


class ConversationSummary(BaseModel):
    """Summary of a user conversation thread for list views."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    last_message_preview: Optional[str] = None


class ConversationDetail(BaseModel):
    """Detailed conversation view containing metadata and message history."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = []


class ConversationRenameRequest(BaseModel):
    """Payload for renaming a conversation thread."""
    title: str = Field(..., min_length=1, max_length=255, description="New title for the conversation")
