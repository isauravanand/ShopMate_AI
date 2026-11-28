"""Semantic Retriever implementation combining vector search with category filtering."""

import logging
import time
from typing import List, Optional, Dict, Any
from qdrant_client.http import models as qmodels

from app.rag import config
from app.rag.client import QdrantManager, get_qdrant_manager
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.schemas import (
    DocumentType,
    ChunkMetadata,
    RetrievedChunk,
    KnowledgeSearchResult,
)

logger = logging.getLogger("shopmate.rag.retriever")


class SemanticRetriever:
    """Semantic and hybrid retrieval engine for ShopMate AI knowledge base."""

    def __init__(
        self,
        qdrant_mgr: Optional[QdrantManager] = None,
        embedding_svc: Optional[EmbeddingService] = None,
    ):
        self.qdrant_mgr = qdrant_mgr or get_qdrant_manager()
        self.embedding_svc = embedding_svc or get_embedding_service()

    def search(
        self,
        query: str,
        document_type: Optional[DocumentType] = None,
        category: Optional[str] = None,
        product_id: Optional[int] = None,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
    ) -> KnowledgeSearchResult:
        """Execute semantic vector search with optional metadata filtering."""
        start_time = time.time()
        clean_query = (query or "").strip()
        if not clean_query:
            return KnowledgeSearchResult(
                query="",
                total_retrieved=0,
                chunks=[],
                has_results=False,
                message="Search query cannot be empty.",
            )

        # Enforce query length limits
        if len(clean_query) > config.RAG_MAX_QUERY_LENGTH:
            clean_query = clean_query[:config.RAG_MAX_QUERY_LENGTH].strip()

        k = max(1, min(top_k if top_k is not None else config.RAG_TOP_K, 10))
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else config.RAG_SIMILARITY_THRESHOLD
        )

        client = self.qdrant_mgr.client
        if client is None or not self.qdrant_mgr.is_available():
            logger.warning("RAG retrieval requested but Qdrant vector database is unavailable.")
            return KnowledgeSearchResult(
                query=clean_query,
                total_retrieved=0,
                chunks=[],
                has_results=False,
                message="Vector search service is currently unavailable.",
            )

        try:
            # 1. Embed user query
            query_vector = self.embedding_svc.embed_text(clean_query)

            # 2. Build metadata filters
            must_filters = []
            if document_type:
                must_filters.append(
                    qmodels.FieldCondition(
                        key="document_type",
                        match=qmodels.MatchValue(value=document_type.value),
                    )
                )
            if category and category.strip():
                must_filters.append(
                    qmodels.FieldCondition(
                        key="category",
                        match=qmodels.MatchValue(value=category.strip()),
                    )
                )
            if product_id is not None:
                must_filters.append(
                    qmodels.FieldCondition(
                        key="product_id",
                        match=qmodels.MatchValue(value=product_id),
                    )
                )

            query_filter = qmodels.Filter(must=must_filters) if must_filters else None

            # 3. Vector search
            if hasattr(client, "query_points"):
                query_res = client.query_points(
                    collection_name=self.qdrant_mgr.collection_name,
                    query=query_vector,
                    query_filter=query_filter,
                    limit=k * 2,
                    score_threshold=threshold,
                    with_payload=True,
                )
                search_results = query_res.points
            else:
                search_results = client.search(
                    collection_name=self.qdrant_mgr.collection_name,
                    query_vector=query_vector,
                    query_filter=query_filter,
                    limit=k * 2,
                    score_threshold=threshold,
                    with_payload=True,
                )

            # 4. Filter and build retrieved chunks
            retrieved_chunks: List[RetrievedChunk] = []
            seen_hashes = set()

            for hit in search_results:
                payload = hit.payload or {}
                content = payload.get("content", "")
                c_hash = payload.get("content_hash", "")
                if c_hash in seen_hashes:
                    continue
                seen_hashes.add(c_hash)

                source = payload.get("source", "ShopMate Knowledge Base")
                title = payload.get("title", "Article")
                doc_type_val = payload.get("document_type", DocumentType.STORE_POLICY.value)

                meta = ChunkMetadata(
                    document_id=payload.get("document_id", str(hit.id)),
                    document_type=DocumentType(doc_type_val),
                    source=source,
                    title=title,
                    product_id=payload.get("product_id"),
                    product_slug=payload.get("product_slug"),
                    category=payload.get("category"),
                    chunk_index=payload.get("chunk_index", 0),
                    content_hash=c_hash,
                    updated_at=payload.get("updated_at", ""),
                    is_verified=payload.get("is_verified", False),
                    verification_status=payload.get("verification_status", "DEMO_UNVERIFIED"),
                )

                retrieved_chunks.append(
                    RetrievedChunk(
                        chunk_id=str(hit.id),
                        content=content,
                        score=round(float(hit.score), 4),
                        metadata=meta,
                        citation=f"[{title}]({source})",
                    )
                )

                if len(retrieved_chunks) >= k:
                    break

            duration_ms = (time.time() - start_time) * 1000
            logger.info(
                f"RAG search executed in {duration_ms:.1f}ms: "
                f"query='{clean_query[:40]}...', results={len(retrieved_chunks)}"
            )

            msg = (
                f"Retrieved {len(retrieved_chunks)} relevant knowledge chunk(s)."
                if retrieved_chunks
                else "No relevant knowledge or policy documents matched your query."
            )

            return KnowledgeSearchResult(
                query=clean_query,
                total_retrieved=len(retrieved_chunks),
                chunks=retrieved_chunks,
                has_results=len(retrieved_chunks) > 0,
                message=msg,
            )

        except Exception as e:
            logger.error(f"Error during RAG semantic retrieval: {e}", exc_info=True)
            return KnowledgeSearchResult(
                query=clean_query,
                total_retrieved=0,
                chunks=[],
                has_results=False,
                message=f"Error executing semantic search: {str(e)}",
            )


def get_retriever() -> SemanticRetriever:
    """Return the global SemanticRetriever singleton."""
    return SemanticRetriever()
