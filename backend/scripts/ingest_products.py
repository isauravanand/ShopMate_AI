"""CLI script to ingest catalog products from PostgreSQL into Qdrant."""

import sys
import os
import argparse
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.db import SessionLocal
from app.rag.service import get_rag_service


def main():
    parser = argparse.ArgumentParser(description="Ingest PostgreSQL products into Qdrant vector database.")
    parser.add_argument("--force", action="store_true", help="Force re-embedding of all products even if unchanged")
    args = parser.parse_args()

    print("[ShopMate RAG] Starting Product Catalog Ingestion...")
    db = SessionLocal()
    try:
        rag_svc = get_rag_service()
        stats = rag_svc.ingestion.ingest_products(db, force=args.force)
        print(f"[ShopMate RAG] Ingestion Complete!")
        print(f"  - Total Products: {stats.get('total_products')}")
        print(f"  - Chunks Created: {stats.get('chunks_created')}")
        print(f"  - Chunks Skipped (Unchanged): {stats.get('chunks_skipped_unchanged')}")
        print(f"  - Stale Products Deleted: {stats.get('stale_products_deleted')}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
