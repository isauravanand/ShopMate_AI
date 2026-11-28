import uuid
from typing import List, Optional, Union, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from fastapi import HTTPException, status

from app.models.sqlalchemy.conversation import Conversation, Message


class ConversationService:
    @staticmethod
    def create_conversation(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        title: Optional[str] = None,
    ) -> Conversation:
        """Create a new conversation belonging exclusively to the authenticated user."""
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        clean_title = title.strip() if title and title.strip() else None
        conversation = Conversation(
            user_id=user_uuid,
            title=clean_title,
        )
        db.add(conversation)
        try:
            db.commit()
            db.refresh(conversation)
            return conversation
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def get_conversation(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        conversation_id: Union[uuid.UUID, str],
    ) -> Conversation:
        """Fetch conversation ensuring the authenticated user owns it.

        Returns 404 if the conversation does not exist or belongs to another user (preventing IDOR).
        """
        if isinstance(user_uuid, str):
            try:
                user_uuid = uuid.UUID(user_uuid)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        if isinstance(conversation_id, str):
            try:
                conversation_id = uuid.UUID(conversation_id)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv or conv.user_id != user_uuid:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
        return conv

    @staticmethod
    def get_user_conversations(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        limit: int = 50,
        offset: int = 0,
    ) -> List[Conversation]:
        """Fetch paginated conversations belonging strictly to the authenticated user."""
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        return (
            db.query(Conversation)
            .filter(Conversation.user_id == user_uuid)
            .order_by(desc(Conversation.updated_at))
            .offset(offset)
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_conversation_messages(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        conversation_id: Union[uuid.UUID, str],
        limit: int = 100,
        offset: int = 0,
    ) -> List[Message]:
        """Fetch all messages for an owned conversation in chronological order."""
        conv = ConversationService.get_conversation(db, user_uuid, conversation_id)
        return (
            db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_recent_history_for_agent(
        db: Session,
        conversation_id: uuid.UUID,
        limit: int = 20,
    ) -> List[Message]:
        """Fetch the most recent N messages in chronological order to supply as LLM context."""
        recent_desc = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
            .all()
        )
        return list(reversed(recent_desc))

    @staticmethod
    def rename_conversation(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        conversation_id: Union[uuid.UUID, str],
        title: str,
    ) -> Conversation:
        """Rename an owned conversation."""
        conv = ConversationService.get_conversation(db, user_uuid, conversation_id)
        clean_title = title.strip()
        if not clean_title:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conversation title cannot be empty",
            )
        conv.title = clean_title[:255]
        conv.updated_at = func.now()
        try:
            db.commit()
            db.refresh(conv)
            return conv
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def delete_conversation(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        conversation_id: Union[uuid.UUID, str],
    ) -> bool:
        """Safely delete an owned conversation and all its cascaded messages."""
        conv = ConversationService.get_conversation(db, user_uuid, conversation_id)
        try:
            db.delete(conv)
            db.commit()
            return True
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def save_message(
        db: Session,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Message:
        """Persist a message (user or assistant) and refresh the conversation updated timestamp."""
        if role not in ("user", "assistant"):
            raise ValueError(f"Invalid message role '{role}'")

        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            message_metadata=metadata,
        )
        db.add(msg)
        try:
            db.query(Conversation).filter(Conversation.id == conversation_id).update(
                {"updated_at": func.now()},
                synchronize_session=False,
            )
            db.commit()
            db.refresh(msg)
            return msg
        except Exception:
            db.rollback()
            raise
