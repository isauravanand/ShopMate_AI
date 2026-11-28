# ShopMate AI — Hybrid RAG Architecture & Qdrant Integration

This document specifies the technical design, data flow, operational procedures, and evaluation metrics for the **Hybrid Retrieval-Augmented Generation (RAG)** pipeline implemented in ShopMate AI (Task 12).

---

## 1. High-Level Architecture & Hybrid Retrieval Principle

ShopMate AI employs a **Hybrid Retrieval** architecture that strictly separates semantic discovery from transactional truth:

```
                            [ Customer Query ]
                                    |
                                    v
                     [ Pydantic AI Shopping Agent ]
                    (Groq: openai/gpt-oss-120b Model)
                                    |
          +-------------------------+-------------------------+
          |                                                   |
 [Transactional / Authoritative Data]               [Semantic / Knowledge Data]
          |                                                   |
          v                                                   v
   PostgreSQL 18                                         Qdrant 1.20
   (SQLAlchemy 2.0 ORM)                          (FastEmbed: all-MiniLM-L6-v2)
   - Live Prices & Discounts                         - 30-Day Return Policy
   - Real-time Size Stock Levels                     - Refund Processing Timeline
   - Relational Product IDs & Slugs                  - Shipping Rates ($75 Free Tier)
   - Cart Item Mutations                             - 1-Year Limited Warranty
   - User Sessions & Auth                            - Sizing & Fit Conversion Guides
                                                     - Product Care & Semantic Features
```

### Architectural Division of Responsibility

| Data Domain | Storage Engine | Query Mechanism | Why |
| :--- | :--- | :--- | :--- |
| **Live Product Prices** | **PostgreSQL** | `get_product_details`, `search_products` | Prevents price hallucination or stale cached discounts. |
| **Inventory & Size Availability** | **PostgreSQL** | `ProductSize.stock_quantity` | Prevents overselling or promising out-of-stock sizes. |
| **Cart & User Identity** | **PostgreSQL** | JWT Auth + Foreign Keys | Cryptographically enforces IDOR tenant boundaries. |
| **Store Policies & Logistics** | **Qdrant** | `search_knowledge_base` | Dense vector semantic search over return, shipping, and warranty rules. |
| **Product Semantic Attributes** | **Qdrant** | `search_knowledge_base` | Natural language feature matching (e.g. "breathable linen", "relaxed fit"). |

---

## 2. Qdrant & Embedding Setup

### Qdrant Vector Database
- **Collection Name:** `shopmate_knowledge`
- **Vector Dimension:** `384`
- **Distance Metric:** `Cosine`
- **Payload Indexes:** `document_type`, `category`, `product_id`, `product_slug`
- **Storage Modes Supported:**
  1. **Embedded Local Disk (Default):** Runs directly in-process storing data in `./qdrant_storage` (Zero Docker or cloud account needed).
  2. **In-Memory (`:memory:`):** Ultra-fast ephemeral storage for unit testing and CI pipelines.
  3. **Docker Container:** `docker run -p 6333:6333 -p 6334:6334 -v ${PWD}/qdrant_storage:/qdrant/storage:z qdrant/qdrant`
  4. **Qdrant Cloud:** Set `QDRANT_URL=https://<cluster>.qdrant.io` and `QDRANT_API_KEY=<token>`.

### Embedding Pipeline
- **Model:** `sentence-transformers/all-MiniLM-L6-v2`
- **Engine:** FastEmbed (ONNX Runtime)
- **Dimensionality:** 384 dimensions
- **Hardware Requirements:** CPU-friendly; runs on standard x86_64 / Windows without requiring a dedicated CUDA GPU.
- **Deduplication:** SHA-256 hash caching prevents re-embedding unchanged documents.

---

## 3. Environment Variables Reference

Add the following to [backend/.env](file:///c:/Users/saura/ShopMate-AI/backend/.env):

```ini
# =====================================================================
# Qdrant & Hybrid RAG Configuration
# =====================================================================
RAG_ENABLED=true
# Leave empty for local embedded storage (./qdrant_storage) or set to remote URL
QDRANT_URL=
QDRANT_API_KEY=
QDRANT_COLLECTION_NAME=shopmate_knowledge
QDRANT_LOCAL_PATH=./qdrant_storage
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384
RAG_SIMILARITY_THRESHOLD=0.35
RAG_TOP_K=4
```

---

## 4. Ingestion Pipeline & PowerShell Commands

All commands should be executed from the `backend/` directory in Windows PowerShell:

### 1. Ingest Knowledge Documents (Policies, Shipping, Warranty, FAQs)
```powershell
python scripts/ingest_knowledge.py
```
*Force re-index:*
```powershell
python scripts/ingest_knowledge.py --force
```

### 2. Ingest Product Catalog from PostgreSQL
```powershell
python scripts/ingest_products.py
```
*Force re-index:*
```powershell
python scripts/ingest_products.py --force
```

---

## 5. Pydantic AI Agent Integration

The AI agent has a registered tool: `search_knowledge_base`.

### Tool Signature
```python
def search_knowledge_base(
    ctx: RunContext[AgentDeps],
    query: str,
    category: Optional[str] = None,
    top_k: int = 4,
) -> KnowledgeBaseResult:
    """Search the store knowledge base for return policies, refunds, shipping, warranties, FAQs, or semantic product attributes."""
```

### Guardrail Instructions in System Prompt:
1. **Source Citation:** The assistant cites document sources where applicable (e.g. `"According to ShopMate's 30-Day Return Policy..."`).
2. **No Policy Invention:** If an inquiry cannot be answered by the retrieved passages, the assistant clearly states the policy is not on record and refers the customer to customer support.
3. **Price/Stock Segregation:** The assistant is explicitly prohibited from answering live pricing or inventory queries using vector chunks; it must always use `search_products` or `get_product_details`.

---

## 6. Verification & Evaluation Commands

### Run Dedicated RAG Unit and Integration Suite (20 Tests)
```powershell
pytest tests/test_rag_pipeline.py -v
```

### Run 25-Scenario RAG Benchmark Evaluation Suite
```powershell
python tests/rag/rag_eval_runner.py
```

### Run Full Backend Test Suite (204 Tests)
```powershell
pytest tests/ -q
```

---

## 7. Troubleshooting

- **Qdrant Connection Failed:** Verify if `QDRANT_URL` is set to an unreachable address. Clear `QDRANT_URL` in `.env` to fall back to the embedded local storage mode.
- **Missing HuggingFace Cache Symlinks Warning on Windows:** This is normal on Windows systems without Developer Mode enabled. FastEmbed automatically handles copy fallbacks without affecting vector generation.
- **Stale Product Information:** Run `python scripts/ingest_products.py --force` to synchronize catalog updates and purge deleted products from Qdrant.
