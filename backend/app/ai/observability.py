"""Structured Observability, Redaction, and Logging for ShopMate AI.

Provides structured JSON audit events and optional Logfire instrumentation.
Ensures zero secret leakage (API keys, JWTs, passwords, and PII are redacted).
"""

import json
import logging
import time
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone

from app import config

logger = logging.getLogger("shopmate.ai.telemetry")

# Keys whose values must never appear in telemetry or logs
SENSITIVE_KEYS = {
    "password",
    "hashed_password",
    "salt",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "api_key",
    "groq_api_key",
    "jwt_secret_key",
    "secret",
}


def scrub_sensitive_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively scrub known credential and secret keys from a dictionary."""
    scrubbed = {}
    for k, v in data.items():
        if k.lower() in SENSITIVE_KEYS:
            scrubbed[k] = "[REDACTED]"
        elif isinstance(v, dict):
            scrubbed[k] = scrub_sensitive_dict(v)
        elif isinstance(v, list):
            scrubbed[k] = [
                scrub_sensitive_dict(item) if isinstance(item, dict) else item
                for item in v
            ]
        elif isinstance(v, str) and ("gsk_" in v or "Bearer " in v):
            scrubbed[k] = "[REDACTED_SECRET]"
        else:
            scrubbed[k] = v
    return scrubbed


def log_ai_request_metrics(
    request_id: str,
    conversation_id: Optional[str],
    user_id: Optional[str],
    model: str,
    duration_ms: float,
    status: str,
    tools_invoked: Optional[List[str]] = None,
    tokens_usage: Optional[Dict[str, int]] = None,
    error_category: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """Emit a structured JSON log entry for an AI Assistant transaction."""
    # Mask user ID to preserve privacy while maintaining correlation
    masked_user = (f"{user_id[:8]}..." if user_id else "anonymous")

    event = {
        "event_type": "ai_assistant_turn",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "conversation_id": conversation_id,
        "user_id": masked_user,
        "model": model,
        "duration_ms": round(duration_ms, 2),
        "status": status,
        "tools_invoked": tools_invoked or [],
        "tokens": tokens_usage or {},
    }

    if error_category:
        event["error_category"] = error_category
    if error_message:
        # Sanitize error message to avoid secret leaking in exceptions
        safe_msg = error_message
        for secret_str in [config.GROQ_API_KEY, config.JWT_SECRET_KEY]:
            if secret_str:
                safe_msg = safe_msg.replace(secret_str, "[REDACTED]")
        event["error_message"] = safe_msg[:200]

    logger.info(json.dumps(event))


# Optional Logfire Instrumentation
_logfire_initialized = False

def init_logfire() -> bool:
    """Initialize Pydantic Logfire if enabled via configuration.
    
    Returns True if Logfire was initialized, False otherwise.
    """
    global _logfire_initialized
    if not config.ENABLE_LOGFIRE:
        return False

    try:
        import logfire
        if config.LOGFIRE_TOKEN:
            logfire.configure(token=config.LOGFIRE_TOKEN, send_to_logfire=True)
        else:
            logfire.configure(send_to_logfire=False)
        _logfire_initialized = True
        logger.info("Logfire instrumentation initialized successfully.")
        return True
    except Exception as e:
        logger.warning(f"Failed to initialize Logfire: {e}. AI service continues with standard logging.")
        return False
