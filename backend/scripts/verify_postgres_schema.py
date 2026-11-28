import os
import sys
sys.path.insert(0, os.path.abspath("."))
import json
from sqlalchemy import text
from app.db import get_db

def verify_db():
    db = next(get_db())
    
    # 1. Query information_schema.columns directly
    col_query = text("""
        SELECT table_name, column_name, data_type, udt_name, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'products' AND column_name = 'specifications';
    """)
    col_row = db.execute(col_query).mappings().first()
    
    # 2. Query alembic_version
    alembic_query = text("SELECT version_num FROM alembic_version;")
    alembic_row = db.execute(alembic_query).mappings().first()
    
    # 3. Product counts & specifications coverage
    stats_query = text("""
        SELECT 
            COUNT(*) as total_products,
            COUNT(CASE WHEN specifications IS NOT NULL THEN 1 END) as with_specs,
            COUNT(CASE WHEN specifications IS NULL THEN 1 END) as without_specs,
            MIN(id) as min_id,
            MAX(id) as max_id,
            MIN(price) as min_price,
            MAX(price) as max_price
        FROM products;
    """)
    stats_row = db.execute(stats_query).mappings().first()
    
    # 4. Category breakdown
    cat_query = text("""
        SELECT product_type, COUNT(*) as count,
               COUNT(CASE WHEN specifications IS NOT NULL THEN 1 END) as count_with_specs
        FROM products
        GROUP BY product_type
        ORDER BY count DESC;
    """)
    cat_rows = db.execute(cat_query).mappings().all()
    
    # 5. Inventory counts across variants
    inv_query = text("""
        SELECT 
            COUNT(*) as total_variants,
            SUM(stock_quantity) as total_units_in_stock,
            COUNT(CASE WHEN stock_quantity = 0 THEN 1 END) as zero_stock_variants
        FROM product_sizes;
    """)
    inv_row = db.execute(inv_query).mappings().first()
    
    # 6. Sample product specification check
    sample_query = text("""
        SELECT id, product_name, product_type, price, sale_price, specifications
        FROM products
        WHERE specifications IS NOT NULL
        LIMIT 3;
    """)
    samples = db.execute(sample_query).mappings().all()

    result = {
        "column_info": dict(col_row) if col_row else None,
        "alembic_version": alembic_row["version_num"] if alembic_row else None,
        "product_stats": dict(stats_row) if stats_row else None,
        "category_breakdown": [dict(r) for r in cat_rows],
        "inventory_stats": dict(inv_row) if inv_row else None,
        "sample_specs": [
            {
                "id": s["id"],
                "name": s["product_name"],
                "type": s["product_type"],
                "price": float(s["price"]),
                "sale_price": float(s["sale_price"]) if s["sale_price"] is not None else None,
                "specs": s["specifications"]
            }
            for s in samples
        ]
    }
    
    print(json.dumps(result, indent=2, default=str))

if __name__ == "__main__":
    verify_db()
