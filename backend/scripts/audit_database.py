import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import get_db_session
from app.models.sqlalchemy.product import Product
from sqlalchemy import text

def audit():
    session = get_db_session()
    try:
        # Check column definition in Postgres
        query = text("""
            SELECT column_name, data_type, udt_name, is_nullable
            FROM information_schema.columns 
            WHERE table_name = 'products' AND column_name = 'specifications'
        """)
        col_info = session.execute(query).fetchall()
        print("COL_INFO:", col_info)

        # Check total products
        total = session.query(Product).count()
        print("TOTAL_PRODUCTS:", total)

        # Check products with specifications
        with_specs = session.query(Product).filter(Product.specifications.isnot(None)).count()
        print("WITH_SPECS:", with_specs)

        # Check category-wise count and specs coverage
        cat_counts = session.execute(text("""
            SELECT 
                COALESCE(product_type, 'Uncategorized') as category,
                COUNT(*) as total_count,
                COUNT(specifications) as specs_count
            FROM products
            GROUP BY product_type
            ORDER BY total_count DESC
        """)).fetchall()
        print("CATEGORY_COVERAGE:")
        for r in cat_counts:
            print(f"  {r[0]}: Total={r[1]}, WithSpecs={r[2]}")

        # Sample a few specifications
        samples = session.query(Product.id, Product.product_name, Product.product_type, Product.price, Product.specifications).limit(5).all()
        print("SAMPLE_PRODUCTS:")
        for s in samples:
            print(f"  ID={s[0]}, Name={s[1]}, Type={s[2]}, Price={s[3]}, Specs={s[4]}")

        # Check Alembic current revision
        elem = session.execute(text("SELECT version_num FROM alembic_version")).fetchall()
        print("ALEMBIC_VERSION:", elem)

    finally:
        session.close()

if __name__ == "__main__":
    audit()
