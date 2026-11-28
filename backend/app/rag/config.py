"""RAG and Vector Search Configuration for ShopMate AI."""

import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# Feature flag to enable/disable RAG functionality cleanly
RAG_ENABLED: bool = os.getenv("RAG_ENABLED", "true").strip().lower() in ("true", "1", "yes")

# Qdrant connection settings
# Options:
# 1. Remote/Docker: http://localhost:6333
# 2. Local memory: ":memory:"
# 3. Local disk: path like "./qdrant_storage" (used when URL is empty/unset for effortless dev)
QDRANT_URL: Optional[str] = os.getenv("QDRANT_URL", "").strip() or None
QDRANT_API_KEY: Optional[str] = os.getenv("QDRANT_API_KEY", "").strip() or None
QDRANT_COLLECTION_NAME: str = os.getenv("QDRANT_COLLECTION_NAME", "shopmate_knowledge").strip()
QDRANT_LOCAL_PATH: str = os.getenv("QDRANT_LOCAL_PATH", "./qdrant_storage").strip()

# Embedding model settings (sentence-transformers/all-MiniLM-L6-v2)
EMBEDDING_MODEL_NAME: str = os.getenv(
    "EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
).strip()
EMBEDDING_DIMENSION: int = int(os.getenv("EMBEDDING_DIMENSION", "384"))

# Retrieval hyperparameters
RAG_SIMILARITY_THRESHOLD: float = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))
RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "4"))
RAG_MAX_QUERY_LENGTH: int = int(os.getenv("RAG_MAX_QUERY_LENGTH", "500"))
RAG_BATCH_SIZE: int = int(os.getenv("RAG_BATCH_SIZE", "32"))
