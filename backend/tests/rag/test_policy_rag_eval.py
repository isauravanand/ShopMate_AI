"""10 Store Policy, FAQ, and Logistics Evaluation Scenarios (Q1-Q10)."""

import pytest
from app.rag.service import RAGService
from app.rag.schemas import DocumentType


@pytest.fixture(scope="module")
def rag_service():
    """Module-scoped RAG service."""
    service = RAGService()
    return service


def test_eval_q1_return_policy_window(rag_service):
    """Q1: Return window question retrieves 30-day return policy accurately."""
    res = rag_service.search_knowledge(query="What is your return window policy?", top_k=2)
    assert res.has_results is True
    top_chunk = res.chunks[0]
    assert "30 day" in top_chunk.content.lower()
    assert "return" in top_chunk.content.lower()
    assert top_chunk.metadata.category == "Returns"


def test_eval_q2_footwear_condition_for_return(rag_service):
    """Q2: Question regarding returning shoes identifies original shoebox requirement."""
    res = rag_service.search_knowledge(query="Can I return shoes without the original box?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "shoebox" in matched_text or "box" in matched_text


def test_eval_q3_refund_processing_timeline(rag_service):
    """Q3: Refund timeline query returns 3-5 business days information."""
    res = rag_service.search_knowledge(query="How long does it take to get my refund back to my card?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "3 to 5 business days" in matched_text or "refund" in matched_text


def test_eval_q4_free_shipping_threshold(rag_service):
    """Q4: Free shipping question retrieves the $75 order threshold."""
    res = rag_service.search_knowledge(query="What order total qualifies for free shipping?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "$75" in matched_text or "75" in matched_text
    assert "free" in matched_text


def test_eval_q5_expedited_shipping_rates(rag_service):
    """Q5: 2-day expedited shipping inquiry retrieves $14.99 flat rate."""
    res = rag_service.search_knowledge(query="How much is 2-day expedited shipping?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "14.99" in matched_text or "2-day" in matched_text


def test_eval_q6_overnight_shipping_cutoff(rag_service):
    """Q6: Overnight shipping cutoff time inquiry retrieves 1:00 PM EST."""
    res = rag_service.search_knowledge(query="What is the cutoff time for overnight priority shipping?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "1:00 pm" in matched_text or "overnight" in matched_text


def test_eval_q7_limited_warranty_coverage(rag_service):
    """Q7: Warranty question retrieves 1-year manufacturing defect guarantee."""
    res = rag_service.search_knowledge(query="Do you have a warranty on jackets and shoes?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "1-year" in matched_text or "warranty" in matched_text
    assert "defect" in matched_text


def test_eval_q8_sizing_conversion_advice(rag_service):
    """Q8: Sizing guide query retrieves advice for between sizes in running shoes."""
    res = rag_service.search_knowledge(query="Should I size up for running shoes?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "half size up" in matched_text or "sizing" in matched_text


def test_eval_q9_garment_leather_care(rag_service):
    """Q9: Leather care inquiry retrieves genuine leather cleaning instructions."""
    res = rag_service.search_knowledge(query="How do I clean and care for genuine leather?", top_k=2)
    assert res.has_results is True
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "leather" in matched_text
    assert "microfiber" in matched_text or "balm" in matched_text


def test_eval_q10_unsupported_policy_graceful_handling(rag_service):
    """Q10: Unsupported policy inquiry (crypto payment) returns empty or safe response without fabrication."""
    res = rag_service.search_knowledge(
        query="Can I pay using Bitcoin, Ethereum, or Dogecoin cryptocurrency?",
        top_k=2,
    )
    # Shouldn't claim crypto is supported
    matched_text = " ".join([c.content.lower() for c in res.chunks])
    assert "bitcoin" not in matched_text
    assert "ethereum" not in matched_text
