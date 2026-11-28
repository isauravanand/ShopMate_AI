from dataclasses import dataclass
from typing import Optional
from sqlalchemy.orm import Session
from app.models.sqlalchemy.user import User


@dataclass
class AgentDeps:
    """Dependencies injected into the AI agent and tools.

    Security & Architecture Rules:
    1. Reuses the request-scoped database session from get_db. Never create a second session system.
    2. Uses authenticated User context from backend JWT verification (UserServices.get_current_user).
    3. Never trust a user ID or tenant identifier supplied by the LLM prompt.
    4. Does not expose raw database execution or arbitrary SQL capabilities to the agent.
    """
    db: Session
    current_user: Optional[User] = None
    session_id: Optional[str] = None
    collected_products: Optional[list] = None
