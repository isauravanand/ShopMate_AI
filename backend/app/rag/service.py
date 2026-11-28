"""High-level RAG service interface for application startup and tools."""

import logging
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.rag import config
from app.rag.client import QdrantManager, get_qdrant_manager
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.ingestion import IngestionPipeline
from app.rag.knowledge_data import STORE_KNOWLEDGE_DOCS
from app.rag.retriever import SemanticRetriever, get_retriever
from app.rag.schemas import DocumentType, KnowledgeSearchResult

logger = logging.getLogger("shopmate.rag.service")


class RAGService:
    """Unified service orchestrating ingestion, retrieval, and vector lifecycle."""

    def __init__(
        self,
        qdrant_mgr: Optional[QdrantManager] = None,
        embedding_svc: Optional[EmbeddingService] = None,
        retriever: Optional[SemanticRetriever] = None,
    ):
        self.qdrant_mgr = qdrant_mgr or get_qdrant_manager()
        self.embedding_svc = embedding_svc or get_embedding_service()
        self.retriever = retriever or get_retriever()
        self.ingestion = IngestionPipeline(
            qdrant_mgr=self.qdrant_mgr,
            embedding_svc=self.embedding_svc,
        )

    def is_available(self) -> bool:
        """Check if RAG service is active and Qdrant is connected."""
        return self.qdrant_mgr.is_available()

    def search_knowledge(
        self,
        query: str,
        category: Optional[str] = None,
        document_type: Optional[DocumentType] = None,
        top_k: Optional[int] = None,
    ) -> KnowledgeSearchResult:
        """Search across store policies, FAQs, and product knowledge."""
        return self.retriever.search(
            query=query,
            category=category,
            document_type=document_type,
            top_k=top_k,
        )

    def initialize_knowledge_base(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """Bootstrap vector store with policies and catalog products upon startup."""
        if not config.RAG_ENABLED or not self.qdrant_mgr.is_available():
            return {"status": "skipped", "reason": "RAG disabled or Qdrant unavailable"}

        # 1. Ingest built-in store policies and FAQs
        policy_stats = self.ingestion.ingest_knowledge_docs(STORE_KNOWLEDGE_DOCS)

        # 2. Ingest catalog products if db session provided
        product_stats = {}
        if db is not None:
            product_stats = self.ingestion.ingest_products(db)

        return {
            "status": "initialized",
            "policies": policy_stats,
            "products": product_stats,
        }


# Singleton instance
_rag_service: Optional[RAGService] = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
