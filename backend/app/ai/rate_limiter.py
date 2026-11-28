"""Thread-safe sliding-window rate limiter for the ShopMate AI assistant API.

Guarantees rate limits are enforced per authenticated customer (or IP) to protect
Groq API quotas and prevent resource exhaustion.
"""

import time
import threading
from collections import deque
from typing import Dict, Tuple, Optional
from fastapi import HTTPException, status, Request

from app import config


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter."""

    def __init__(self, requests_per_minute: int = 30, window_seconds: int = 60):
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds
        self._history: Dict[str, deque] = {}
        self._lock = threading.Lock()

    def is_allowed(self, client_key: str) -> Tuple[bool, int]:
        """Check if a request is allowed for the given client key.

        Returns:
            (allowed: bool, retry_after_seconds: int)
        """
        now = time.time()
        window_start = now - self.window_seconds

        with self._lock:
            if client_key not in self._history:
                self._history[client_key] = deque()

            queue = self._history[client_key]

            # Prune timestamps older than window
            while queue and queue[0] < window_start:
                queue.popleft()

            if len(queue) < self.requests_per_minute:
                queue.append(now)
                return True, 0
            else:
                oldest_in_window = queue[0]
                retry_after = max(1, int(oldest_in_window + self.window_seconds - now))
                return False, retry_after

    def reset(self, client_key: Optional[str] = None) -> None:
        """Reset rate limit history for a key or all keys (useful in unit tests)."""
        with self._lock:
            if client_key:
                self._history.pop(client_key, None)
            else:
                self._history.clear()


# Global singleton rate limiter instance for AI Assistant
chat_rate_limiter = SlidingWindowRateLimiter(
    requests_per_minute=config.AI_RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)


def enforce_chat_rate_limit(client_key: str) -> None:
    """Enforce the chat rate limit, raising HTTP 429 if exceeded."""
    allowed, retry_after = chat_rate_limiter.is_allowed(client_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. You have made too many requests. Please wait {retry_after} seconds before retrying.",
            headers={"Retry-After": str(retry_after)},
        )
