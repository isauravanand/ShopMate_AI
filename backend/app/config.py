import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

DATABASE = {
    'dialect': 'postgresql',
    'driver': 'psycopg2',
    'username': os.getenv('POSTGRES_USER', 'postgres'),
    'password': os.getenv('POSTGRES_PASSWORD', 'postgres'),
    'host': os.getenv('POSTGRES_HOST', 'localhost'),
    'port': os.getenv('POSTGRES_PORT', '5432'),
    'database': os.getenv('POSTGRES_DB', 'shopmate_db'),
}

# Known insecure placeholder secrets that must never be used in production or staging
INSECURE_JWT_PLACEHOLDERS = {
    "your_secret_key",
    "secret",
    "changeme",
    "shopmate-secure-jwt-secret-key-change-in-production-min32bytes",
    "replace-with-a-secure-random-32-byte-hex-or-base64-secret",
    "dev-only-local-secret-do-not-use-in-production-min32",
}

DEV_DEFAULT_JWT_SECRET = "shopmate-dev-only-local-secret-not-for-production-min32"


def validate_jwt_secret(secret: Optional[str], environment: Optional[str] = None) -> str:
    """Validate the JWT secret key based on deployment environment.

    In production and staging environments:
      - Secret must be explicitly provided and non-empty.
      - Secret must NOT match any known insecure placeholder.
      - Secret must be at least 32 characters long.

    In development and test environments:
      - A clearly marked development-only fallback is used if no secret is set.
    """
    env = (environment or os.getenv("ENVIRONMENT") or os.getenv("ENV") or "development").strip().lower()
    is_production = env in ("production", "prod", "staging")

    if is_production:
        if not secret or not secret.strip():
            raise ValueError(
                f"FATAL: JWT_SECRET_KEY is required and cannot be empty in {env} environment."
            )
        clean_secret = secret.strip()
        if clean_secret in INSECURE_JWT_PLACEHOLDERS:
            raise ValueError(
                f"FATAL: Known insecure placeholder detected in JWT_SECRET_KEY for {env} environment. "
                "You must configure a strong, random production secret (minimum 32 characters)."
            )
        if len(clean_secret) < 32:
            raise ValueError(
                f"FATAL: JWT_SECRET_KEY must be at least 32 characters long in {env} environment "
                f"(current length is {len(clean_secret)})."
            )
        return clean_secret

    # Development / Testing fallback path
    if not secret or not secret.strip():
        return DEV_DEFAULT_JWT_SECRET
    return secret.strip()


ENVIRONMENT = os.getenv("ENVIRONMENT", os.getenv("ENV", "development")).strip().lower()
JWT_SECRET_KEY = validate_jwt_secret(os.getenv("JWT_SECRET_KEY"), ENVIRONMENT)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Google OAuth Configuration
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "mock-google-client-id-for-dev")

# AI Assistant & Groq Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
AI_MODEL_NAME = os.getenv("AI_MODEL_NAME", "openai/gpt-oss-120b").strip()
AI_REQUEST_TIMEOUT = float(os.getenv("AI_REQUEST_TIMEOUT", "30.0"))
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "1024"))
AI_CHAT_HISTORY_LIMIT = int(os.getenv("AI_CHAT_HISTORY_LIMIT", "20"))
AI_CHAT_MAX_MESSAGE_LENGTH = int(os.getenv("AI_CHAT_MAX_MESSAGE_LENGTH", "4000"))
AI_MAX_TOOL_CALLS = int(os.getenv("AI_MAX_TOOL_CALLS", "6"))
AI_MAX_REQUEST_CALLS = int(os.getenv("AI_MAX_REQUEST_CALLS", "10"))
AI_RATE_LIMIT_PER_MINUTE = int(os.getenv("AI_RATE_LIMIT_PER_MINUTE", "30"))

# Observability (Logfire) Configuration
ENABLE_LOGFIRE = os.getenv("ENABLE_LOGFIRE", "false").strip().lower() in ("true", "1", "yes")
LOGFIRE_TOKEN = os.getenv("LOGFIRE_TOKEN", "").strip()

# =====================================================================
# Financial, Tax & Shipping Configuration (Production Hardened)
# =====================================================================
from decimal import Decimal

# TAX_RATE: Configurable tax rate as a Decimal (e.g. '0.00' for zero-tax demo, or '0.18' for 18% GST).
# Default is '0.00' (zero-tax demo) to avoid assuming or inferring unverified GST rates.
TAX_RATE = Decimal(os.getenv("TAX_RATE", "0.00"))

# TAX_INCLUSIVE: Whether catalog prices already include tax (True) or tax is added on top (False).
TAX_INCLUSIVE = os.getenv("TAX_INCLUSIVE", "false").strip().lower() in ("true", "1", "yes")

# FREE_SHIPPING_THRESHOLD: Subtotal (in INR ₹) required to qualify for complimentary delivery.
FREE_SHIPPING_THRESHOLD = Decimal(os.getenv("FREE_SHIPPING_THRESHOLD", "999.00"))

# STANDARD_SHIPPING_FEE: Delivery fee (in INR ₹) charged if subtotal is below the threshold.
STANDARD_SHIPPING_FEE = Decimal(os.getenv("STANDARD_SHIPPING_FEE", "99.00"))

# =====================================================================
# Razorpay Payment Gateway Configuration
# =====================================================================
# Use test-mode keys (rzp_test_*) during development. Never commit live keys.
# Obtain from: https://dashboard.razorpay.com/app/keys
RAZORPAY_KEY_ID: str = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET: str = os.getenv("RAZORPAY_KEY_SECRET", "").strip()

# RAZORPAY_WEBHOOK_SECRET is a SEPARATE secret configured in the Razorpay dashboard
# for validating incoming webhook payloads. It is not the same as RAZORPAY_KEY_SECRET.
RAZORPAY_WEBHOOK_SECRET: str = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()

# RAZORPAY_CURRENCY: ISO 4217 currency code (e.g. "INR"). Must match the Razorpay account currency.
RAZORPAY_CURRENCY: str = os.getenv("RAZORPAY_CURRENCY", "INR").strip()
