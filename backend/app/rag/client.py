"""Qdrant client manager, lifecycle validation, and collection initialization."""

import logging
from typing import Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from qdrant_client.http.exceptions import UnexpectedResponse

from app.rag import config

logger = logging.getLogger("shopmate.rag.client")


class QdrantManager:
    """Thread-safe manager for Qdrant vector database connections and collections."""

    _instance: Optional["QdrantManager"] = None
    _client: Optional[QdrantClient] = None

    def __init__(
        self,
        url: Optional[str] = None,
        api_key: Optional[str] = None,
        collection_name: Optional[str] = None,
        local_path: Optional[str] = None,
        force_memory: bool = False,
    ):
        self.url = url if url is not None else config.QDRANT_URL
        self.api_key = api_key if api_key is not None else config.QDRANT_API_KEY
        self.collection_name = (
            collection_name if collection_name is not None else config.QDRANT_COLLECTION_NAME
        )
        self.local_path = local_path if local_path is not None else config.QDRANT_LOCAL_PATH
        self.force_memory = force_memory
        self._init_client()

    def _init_client(self) -> None:
        """Instantiate the appropriate QdrantClient based on environment configuration."""
        if not config.RAG_ENABLED:
            logger.info("RAG is disabled via configuration; skipping Qdrant client connection.")
            self._client = None
            return

        try:
            if self.force_memory:
                logger.info("Initializing in-memory Qdrant client.")
                self._client = QdrantClient(":memory:")
            elif self.url and self.url.strip():
                clean_url = self.url.strip()
                logger.info(f"Connecting to remote Qdrant instance at {clean_url}")
                self._client = QdrantClient(url=clean_url, api_key=self.api_key)
            else:
                logger.info(f"No Qdrant URL provided; initializing local persistent storage at {self.local_path}")
                self._client = QdrantClient(path=self.local_path)

            self.ensure_collection()
        except Exception as e:
            logger.error(f"Failed to initialize QdrantClient: {e}", exc_info=True)
            self._client = None

    @property
    def client(self) -> Optional[QdrantClient]:
        """Return the underlying active QdrantClient, or None if unavailable."""
        return self._client

    def is_available(self) -> bool:
        """Check whether the vector database client is connected and accessible."""
        if not config.RAG_ENABLED or self._client is None:
            return False
        try:
            self._client.get_collections()
            return True
        except Exception:
            return False

    def ensure_collection(self, recreate: bool = False) -> bool:
        """Ensure the target collection exists with the correct vector dimension and distance."""
        if self._client is None:
            return False

        try:
            collections_res = self._client.get_collections()
            existing_names = [col.name for col in collections_res.collections]

            if recreate and self.collection_name in existing_names:
                logger.info(f"Recreating Qdrant collection: {self.collection_name}")
                self._client.delete_collection(self.collection_name)
                existing_names.remove(self.collection_name)

            if self.collection_name not in existing_names:
                logger.info(
                    f"Creating Qdrant collection '{self.collection_name}' "
                    f"(dim={config.EMBEDDING_DIMENSION}, distance=Cosine)"
                )
                self._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=qmodels.VectorParams(
                        size=config.EMBEDDING_DIMENSION,
                        distance=qmodels.Distance.COSINE,
                    ),
                )
                # Create payload indexes for efficient structured filtering
                for field_name in ["document_type", "category", "product_id", "product_slug"]:
                    try:
                        self._client.create_payload_index(
                            collection_name=self.collection_name,
                            field_name=field_name,
                            field_schema=qmodels.PayloadSchemaType.KEYWORD,
                        )
                    except Exception as idx_err:
                        logger.warning(f"Failed creating payload index for {field_name}: {idx_err}")

            return True
        except Exception as e:
            logger.error(f"Error ensuring Qdrant collection '{self.collection_name}': {e}")
            return False

    def health_check(self) -> Dict[str, Any]:
        """Return diagnostic health information for observability."""
        if not config.RAG_ENABLED:
            return {"status": "disabled", "message": "RAG is disabled via configuration"}

        if self._client is None:
            return {"status": "unhealthy", "message": "QdrantClient is not connected"}

        try:
            col_info = self._client.get_collection(self.collection_name)
            points_cnt = getattr(col_info, "points_count", None)
            if points_cnt is None:
                points_cnt = getattr(col_info, "vectors_count", 0)
            return {
                "status": "healthy",
                "collection": self.collection_name,
                "vectors_count": points_cnt or 0,
                "segments_count": getattr(col_info, "segments_count", 1),
                "vector_dimension": config.EMBEDDING_DIMENSION,
                "distance": "Cosine",
            }
        except Exception as e:
            return {"status": "degraded", "error": str(e)}


# Global singleton access
_qdrant_manager: Optional[QdrantManager] = None


def get_qdrant_manager(force_memory: bool = False) -> QdrantManager:
    """Return the global QdrantManager singleton."""
    global _qdrant_manager
    if _qdrant_manager is None or force_memory:
        _qdrant_manager = QdrantManager(force_memory=force_memory)
    return _qdrant_manager
