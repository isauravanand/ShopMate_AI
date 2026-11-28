"""10 Product Semantic Retrieval Evaluation Scenarios (P1-P10)."""

import pytest
from app.rag.service import RAGService
from app.rag.schemas import DocumentType


@pytest.fixture(scope="module")
def rag_service():
    """Module-scoped RAG service with initialized knowledge base."""
    service = RAGService()
    return service


def test_eval_p1_semantic_product_matching(rag_service):
    """P1: Natural language query matches relevant catalog products semantically."""
    res = rag_service.search_knowledge(query="comfortable casual running shoes", top_k=3)
    assert res.has_results is True
    assert len(res.chunks) > 0
    # At least one chunk should match footwear or sneakers
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "shoe" in matched_text or "sneaker" in matched_text or "runner" in matched_text


def test_eval_p2_attribute_matching(rag_service):
    """P2: Query for specific garment attributes matches description."""
    res = rag_service.search_knowledge(query="organic cotton fabric shirts", top_k=3)
    assert res.has_results is True
    assert any("cotton" in c.content.lower() for c in res.chunks)


def test_eval_p3_category_relevance_filtering(rag_service):
    """P3: Filtering by category constrains retrieved results."""
    res = rag_service.retriever.search(
        query="apparel",
        document_type=DocumentType.PRODUCT_KNOWLEDGE,
        top_k=4,
    )
    assert res.has_results is True
    for c in res.chunks:
        assert c.metadata.document_type == DocumentType.PRODUCT_KNOWLEDGE


def test_eval_p4_similar_product_discovery(rag_service):
    """P4: Semantic search finds similar alternative styles."""
    res = rag_service.search_knowledge(query="denim jacket alternatives outerwear", top_k=3)
    assert res.has_results is True
    assert len(res.chunks) >= 1
    scores = [c.score for c in res.chunks]
    assert all(s >= 0.35 for s in scores)


def test_eval_p5_style_intent_resolution(rag_service):
    """P5: Natural language style query (casual relaxed linen apparel) resolves appropriately."""
    res = rag_service.search_knowledge(query="casual relaxed linen shirt apparel", top_k=3)
    assert res.has_results is True
    assert len(res.chunks) > 0


def test_eval_p6_multi_attribute_resolution(rag_service):
    """P6: Multi-attribute query matches products with overlapping features."""
    res = rag_service.search_knowledge(query="warm winter outerwear with zipper", top_k=3)
    assert res.has_results is True


def test_eval_p7_unmatched_product_graceful_handling(rag_service):
    """P7: Query for completely unrepresented concept yields safe empty or zero false matches."""
    res = rag_service.search_knowledge(
        query="nuclear reactor fuel rods enriched uranium components",
        top_k=3,
    )
    # The similarity threshold should exclude completely irrelevant items or return empty
    assert len(res.chunks) == 0 or all(c.score < 0.60 for c in res.chunks)


def test_eval_p8_product_id_metadata_preservation(rag_service):
    """P8: Product knowledge chunks retain valid relational product_id and slug."""
    res = rag_service.retriever.search(
        query="running sneakers",
        document_type=DocumentType.PRODUCT_KNOWLEDGE,
        top_k=2,
    )
    if res.chunks:
        chunk = res.chunks[0]
        assert chunk.metadata.product_id is not None or chunk.metadata.product_slug is not None


def test_eval_p9_slug_metadata_routing(rag_service):
    """P9: Verified citation link format for UI routing."""
    res = rag_service.retriever.search(
        query="jacket",
        document_type=DocumentType.PRODUCT_KNOWLEDGE,
        top_k=2,
    )
    if res.chunks:
        chunk = res.chunks[0]
        assert "[" in chunk.citation and "]" in chunk.citation


def test_eval_p10_live_pricing_inventory_separation(rag_service):
    """P10: Vector metadata does NOT store prices or inventory as authoritative vector truth."""
    res = rag_service.retriever.search(
        query="shoes",
        document_type=DocumentType.PRODUCT_KNOWLEDGE,
        top_k=2,
    )
    for c in res.chunks:
        # Price and stock quantity should not be fields in ChunkMetadata
        assert "price" not in c.metadata.model_fields_set
        assert "stock_quantity" not in c.metadata.model_fields_set
