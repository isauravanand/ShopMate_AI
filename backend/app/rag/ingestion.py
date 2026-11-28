"""Document Ingestion Pipeline for Product Catalog and Store Knowledge Chunks."""

import hashlib
import logging
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from qdrant_client.http import models as qmodels

from app.models.sqlalchemy.product import Product
from app.rag import config
from app.rag.client import QdrantManager, get_qdrant_manager
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.schemas import DocumentType, ChunkMetadata, DocumentChunk

logger = logging.getLogger("shopmate.rag.ingestion")


def generate_stable_point_id(content_or_key: str) -> str:
    """Generate a deterministic UUID v5 from a string key."""
    namespace = uuid.UUID("a3b2c1d0-e4f5-6789-0123-456789abcdef")
    return str(uuid.uuid5(namespace, content_or_key))


class IngestionPipeline:
    """Idempotent ingestion pipeline for products and knowledge documents."""

    def __init__(
        self,
        qdrant_mgr: Optional[QdrantManager] = None,
        embedding_svc: Optional[EmbeddingService] = None,
    ):
        self.qdrant_mgr = qdrant_mgr or get_qdrant_manager()
        self.embedding_svc = embedding_svc or get_embedding_service()

    def chunk_text(self, text: str, max_chars: int = 600, overlap: int = 100) -> List[str]:
        """Split text into overlapping character chunks cleanly on sentence/paragraph breaks."""
        clean = text.strip()
        if not clean:
            return []
        if len(clean) <= max_chars:
            return [clean]

        chunks = []
        start = 0
        text_len = len(clean)
        while start < text_len:
            end = min(start + max_chars, text_len)
            # Find natural punctuation break if not at end
            if end < text_len:
                break_point = max(
                    clean.rfind(". ", start, end),
                    clean.rfind("\n", start, end),
                    clean.rfind("! ", start, end),
                    clean.rfind("? ", start, end),
                )
                if break_point != -1 and break_point > start + 100:
                    end = break_point + 1

            chunk = clean[start:end].strip()
            if chunk:
                chunks.append(chunk)

            if end >= text_len:
                break
            start = max(end - overlap, start + 1)

        return chunks

    def ingest_products(self, db: Session, force: bool = False) -> Dict[str, Any]:
        """Ingest all catalog products from PostgreSQL into Qdrant idempotently."""
        client = self.qdrant_mgr.client
        if client is None:
            raise RuntimeError("QdrantClient is not available. Ingestion aborted.")

        products = db.query(Product).all()
        logger.info(f"Starting product ingestion for {len(products)} products from PostgreSQL.")

        active_product_ids = {p.id for p in products}
        stats = {
            "total_products": len(products),
            "chunks_created": 0,
            "chunks_skipped_unchanged": 0,
            "stale_products_deleted": 0,
        }

        # Step 1: Clean up stale products (products deleted from DB)
        try:
            scroll_res, _ = client.scroll(
                collection_name=self.qdrant_mgr.collection_name,
                scroll_filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="document_type",
                            match=qmodels.MatchValue(value=DocumentType.PRODUCT_KNOWLEDGE.value),
                        )
                    ]
                ),
                limit=1000,
                with_payload=True,
            )
            points_to_delete = []
            for point in scroll_res:
                pid = point.payload.get("product_id") if point.payload else None
                if pid is not None and pid not in active_product_ids:
                    points_to_delete.append(point.id)

            if points_to_delete:
                logger.info(f"Deleting {len(points_to_delete)} stale product points from Qdrant.")
                client.delete(
                    collection_name=self.qdrant_mgr.collection_name,
                    points_selector=qmodels.PointIdsList(points=points_to_delete),
                )
                stats["stale_products_deleted"] = len(points_to_delete)
        except Exception as e:
            logger.warning(f"Non-fatal error checking for stale products: {e}")

        # Step 2: Ingest active products
        chunks_to_upsert: List[DocumentChunk] = []

        for p in products:
            doc_id = f"product_{p.id}"
            category_names = [c.name for c in (p.categories or [])]
            cat_str = ", ".join(category_names) if category_names else (p.product_type or "General")

            # Note: We do NOT store live price or stock as authoritative vector metadata.
            # Live price and stock must come from PostgreSQL at inference time!
            full_text = (
                f"Product: {p.product_name}\n"
                f"Category: {cat_str}\n"
                f"Overview: {p.blurb or ''}\n"
                f"Description: {p.description or ''}"
            ).strip()

            text_chunks = self.chunk_text(full_text, max_chars=600)
            for idx, chunk_content in enumerate(text_chunks):
                content_hash = self.embedding_svc.compute_hash(chunk_content)
                point_id = generate_stable_point_id(f"{doc_id}_{idx}")

                meta = ChunkMetadata(
                    document_id=doc_id,
                    document_type=DocumentType.PRODUCT_KNOWLEDGE,
                    source=f"Product: {p.product_name}",
                    title=p.product_name,
                    product_id=p.id,
                    product_slug=p.slug,
                    category=cat_str,
                    chunk_index=idx,
                    content_hash=content_hash,
                )

                # Check if point already exists with same hash
                if not force:
                    try:
                        existing = client.retrieve(
                            collection_name=self.qdrant_mgr.collection_name,
                            ids=[point_id],
                            with_payload=True,
                        )
                        if existing and existing[0].payload:
                            if existing[0].payload.get("content_hash") == content_hash:
                                stats["chunks_skipped_unchanged"] += 1
                                continue
                    except Exception:
                        pass

                chunks_to_upsert.append(
                    DocumentChunk(
                        chunk_id=point_id,
                        content=chunk_content,
                        metadata=meta,
                    )
                )

        if chunks_to_upsert:
            self._upsert_chunks(chunks_to_upsert)
            stats["chunks_created"] = len(chunks_to_upsert)

        return stats

    def ingest_knowledge_docs(
        self, docs: List[Dict[str, Any]], force: bool = False
    ) -> Dict[str, Any]:
        """Ingest store policies, FAQs, shipping, warranty, and shopping guides."""
        client = self.qdrant_mgr.client
        if client is None:
            raise RuntimeError("QdrantClient is not available. Ingestion aborted.")

        stats = {
            "total_docs": len(docs),
            "chunks_created": 0,
            "chunks_skipped_unchanged": 0,
        }

        chunks_to_upsert: List[DocumentChunk] = []

        for doc in docs:
            doc_id = doc["document_id"]
            doc_type = DocumentType(doc.get("document_type", DocumentType.STORE_POLICY.value))
            title = doc.get("title", doc_id)
            source = doc.get("source", title)
            category = doc.get("category", "General")
            raw_text = doc["content"]

            text_chunks = self.chunk_text(raw_text, max_chars=600)
            for idx, chunk_content in enumerate(text_chunks):
                content_hash = self.embedding_svc.compute_hash(chunk_content)
                point_id = generate_stable_point_id(f"{doc_id}_{idx}")

                meta = ChunkMetadata(
                    document_id=doc_id,
                    document_type=doc_type,
                    source=source,
                    title=title,
                    category=category,
                    chunk_index=idx,
                    content_hash=content_hash,
                    is_verified=doc.get("is_verified", False),
                    verification_status=doc.get("verification_status", "DEMO_UNVERIFIED"),
                    extra=doc.get("extra", {}),
                )

                if not force:
                    try:
                        existing = client.retrieve(
                            collection_name=self.qdrant_mgr.collection_name,
                            ids=[point_id],
                            with_payload=True,
                        )
                        if existing and existing[0].payload:
                            if existing[0].payload.get("content_hash") == content_hash:
                                stats["chunks_skipped_unchanged"] += 1
                                continue
                    except Exception:
                        pass

                chunks_to_upsert.append(
                    DocumentChunk(
                        chunk_id=point_id,
                        content=chunk_content,
                        metadata=meta,
                    )
                )

        if chunks_to_upsert:
            self._upsert_chunks(chunks_to_upsert)
            stats["chunks_created"] = len(chunks_to_upsert)

        return stats

    def _upsert_chunks(self, chunks: List[DocumentChunk]) -> None:
        """Batch vectorizes and upserts points into Qdrant."""
        client = self.qdrant_mgr.client
        if client is None or not chunks:
            return

        texts = [c.content for c in chunks]
        vectors = self.embedding_svc.embed_batch(texts)

        points = []
        for i, chunk in enumerate(chunks):
            points.append(
                qmodels.PointStruct(
                    id=chunk.chunk_id,
                    vector=vectors[i],
                    payload={
                        "content": chunk.content,
                        **chunk.metadata.model_dump(),
                    },
                )
            )

        client.upsert(
            collection_name=self.qdrant_mgr.collection_name,
            points=points,
            wait=True,
        )
        logger.info(f"Successfully upserted {len(points)} chunks into Qdrant collection '{self.qdrant_mgr.collection_name}'")
