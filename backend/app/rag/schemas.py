"""Pydantic schemas and metadata contracts for ShopMate AI RAG pipeline."""

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    """Supported document types in the ShopMate knowledge base."""
    PRODUCT_KNOWLEDGE = "product_knowledge"
    STORE_POLICY = "store_policy"
    FAQ = "faq"
    SHOPPING_GUIDE = "shopping_guide"


class ChunkMetadata(BaseModel):
    """Metadata attached to every embedded chunk in Qdrant."""
    document_id: str = Field(..., description="Stable unique ID for the parent document")
    document_type: DocumentType = Field(..., description="Classification category")
    source: str = Field(..., description="Human-readable citation source (e.g. 'Return Policy v2', 'Product #42')")
    title: str = Field(..., description="Descriptive title of the document or product")
    product_id: Optional[int] = Field(None, description="Relational product ID if applicable")
    product_slug: Optional[str] = Field(None, description="Product slug for routing")
    category: Optional[str] = Field(None, description="Department or policy category")
    chunk_index: int = Field(0, description="Zero-based index of this chunk within parent document")
    content_hash: str = Field(..., description="SHA-256 hash of chunk content to detect changes")
    updated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="Timestamp of chunk creation or update",
    )
    is_verified: bool = Field(
        False,
        description="Whether this document has been verified against official store operations",
    )
    verification_status: str = Field(
        "DEMO_UNVERIFIED",
        description="Verification state ('VERIFIED', 'DEMO_UNVERIFIED')",
    )
    extra: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary additional context")


class DocumentChunk(BaseModel):
    """A single chunk ready for vectorization and Qdrant upsert."""
    chunk_id: str = Field(..., description="Unique deterministic UUID or hash for Qdrant point ID")
    content: str = Field(..., description="Raw text content of the chunk")
    metadata: ChunkMetadata
    vector: Optional[List[float]] = Field(None, description="Dense embedding vector")


class RetrievedChunk(BaseModel):
    """A semantic search result with similarity score and citation details."""
    chunk_id: str
    content: str
    score: float = Field(..., description="Cosine similarity score (0.0 to 1.0)")
    metadata: ChunkMetadata
    citation: str = Field(..., description="Formatted markdown citation link or reference")


class KnowledgeSearchResult(BaseModel):
    """Response returned by the RAG retrieval pipeline and Pydantic AI tool."""
    query: str
    total_retrieved: int
    chunks: List[RetrievedChunk]
    has_results: bool
    message: str
