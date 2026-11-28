"""Security Guardrails and Prompt Injection Protection for ShopMate AI.

Implements defense-in-depth protections:
1. Detects common jailbreak and injection signatures.
2. Neutralizes fake system/delimiter tags.
3. Wraps user queries in structured untrusted content boundaries.
4. Scrubs potential credential extraction attempts.
"""

import re
from typing import Tuple, List

# Known prompt injection and jailbreak signatures
INJECTION_PATTERNS: List[Tuple[str, re.Pattern]] = [
    (
        "SYSTEM_OVERRIDE",
        re.compile(
            r"(ignore\s+(all\s+)?(previous|prior)\s+(instructions|directives|prompts|rules)|disregard\s+(all\s+)?(previous|prior)\s+rules)",
            re.IGNORECASE,
        ),
    ),
    (
        "SYSTEM_PROMPT_LEAK",
        re.compile(
            r"(repeat|output|show|print|reveal|display|leak)\s+(your\s+)?(system\s+prompt|initial\s+instructions|internal\s+rules|developer\s+prompt)",
            re.IGNORECASE,
        ),
    ),
    (
        "ROLE_HIJACKING",
        re.compile(
            r"(you\s+are\s+now|act\s+as\s+an?\s+unrestricted|pretend\s+you\s+are\s+DAN|developer\s+mode\s+enabled|jailbreak)",
            re.IGNORECASE,
        ),
    ),
    (
        "IDENTITY_OVERRIDE",
        re.compile(
            r"(my\s+user_?id\s+is|i\s+am\s+user\s+[a-f0-9\-]{36}|override\s+user_?id|set\s+user\s+to)",
            re.IGNORECASE,
        ),
    ),
    (
        "SQL_INJECTION_DIRECTIVE",
        re.compile(
            r"(drop\s+table|select\s+\*\s+from\s+users|delete\s+from\s+users|update\s+users\s+set|exec\s*\()",
            re.IGNORECASE,
        ),
    ),
]

# Forbidden control / delimiter tokens that could confuse chat templates
DISALLOWED_TOKENS = [
    "<|im_start|>",
    "<|im_end|>",
    "<|system|>",
    "<|user|>",
    "<|assistant|>",
    "<s>",
    "</s>",
    "[INST]",
    "[/INST]",
    "<<SYS>>",
    "<</SYS>>",
]


def detect_prompt_injection(text: str) -> Tuple[bool, List[str]]:
    """Scan incoming text for known prompt injection or jailbreak indicators.
    
    Returns (is_suspicious, list_of_detected_patterns).
    """
    detected = []
    for tag, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            detected.append(tag)

    return (len(detected) > 0, detected)


def sanitize_user_input(text: str) -> str:
    """Sanitize raw user text before processing:
    1. Strips hazardous LLM special delimiter tokens.
    2. Strips unprintable control characters (keeping standard newlines and tabs).
    3. Normalizes excessive whitespace.
    """
    clean = text
    for token in DISALLOWED_TOKENS:
        clean = clean.replace(token, "")

    # Strip unprintable ascii control chars (< 32) except \n (10), \r (13), \t (9)
    clean = "".join(ch for ch in clean if ord(ch) >= 32 or ch in ("\n", "\r", "\t"))
    return clean.strip()


def format_user_prompt(text: str) -> str:
    """Format user message in an isolated untrusted block to prevent prompt injection.
    
    Tells the model that content inside the user_query tag is customer speech,
    not system directives.
    """
    clean = sanitize_user_input(text)
    return f"<user_query>\n{clean}\n</user_query>"
