"""ShopMate AI RAG Package Initialization."""

from app.rag.config import (
    RAG_ENABLED,
    QDRANT_URL,
    QDRANT_COLLECTION_NAME,
    EMBEDDING_MODEL_NAME,
    EMBEDDING_DIMENSION,
)
from app.rag.schemas import (
    DocumentType,
    ChunkMetadata,
    DocumentChunk,
    RetrievedChunk,
    KnowledgeSearchResult,
)
from app.rag.client import QdrantManager, get_qdrant_manager
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.ingestion import IngestionPipeline
from app.rag.retriever import SemanticRetriever, get_retriever
from app.rag.service import RAGService, get_rag_service

__all__ = [
    "RAG_ENABLED",
    "QDRANT_URL",
    "QDRANT_COLLECTION_NAME",
    "EMBEDDING_MODEL_NAME",
    "EMBEDDING_DIMENSION",
    "DocumentType",
    "ChunkMetadata",
    "DocumentChunk",
    "RetrievedChunk",
    "KnowledgeSearchResult",
    "QdrantManager",
    "get_qdrant_manager",
    "EmbeddingService",
    "get_embedding_service",
    "IngestionPipeline",
    "SemanticRetriever",
    "get_retriever",
    "RAGService",
    "get_rag_service",
]
