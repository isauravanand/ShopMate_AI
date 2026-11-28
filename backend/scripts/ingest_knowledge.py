"""CLI script to ingest store policies, FAQs, and guides into Qdrant."""

import sys
import os
import argparse
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.rag.service import get_rag_service
from app.rag.knowledge_data import STORE_KNOWLEDGE_DOCS


def main():
    parser = argparse.ArgumentParser(description="Ingest store policies and FAQs into Qdrant vector database.")
    parser.add_argument("--force", action="store_true", help="Force re-embedding of all documents even if unchanged")
    args = parser.parse_args()

    print("[ShopMate RAG] Starting Knowledge Documents Ingestion...")
    rag_svc = get_rag_service()
    stats = rag_svc.ingestion.ingest_knowledge_docs(STORE_KNOWLEDGE_DOCS, force=args.force)
    print(f"[ShopMate RAG] Ingestion Complete!")
    print(f"  - Total Documents: {stats.get('total_docs')}")
    print(f"  - Chunks Created: {stats.get('chunks_created')}")
    print(f"  - Chunks Skipped (Unchanged): {stats.get('chunks_skipped_unchanged')}")


if __name__ == "__main__":
    main()
