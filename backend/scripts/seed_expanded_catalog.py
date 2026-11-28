"""Idempotent seed script to expand ShopMate AI catalog with 100 realistic demo products.

Features:
- Safe, idempotent execution: checks for existing product slugs before insertion.
- Preserves existing users and products.
- Uses realistic INR pricing, stock levels, variants, categories, and specs.
- Compatible with existing PostgreSQL schema.
"""

import sys
from pathlib import Path

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.db import get_db_session, create_tables
from app.models.sqlalchemy.product import Product, ProductSize
from app.models.sqlalchemy.category import Category
from app.db.expanded_catalog_data import CATEGORIES_DATA, EXPANDED_PRODUCTS


def seed_expanded_catalog(verbose: bool = True) -> dict:
    """Idempotently seed the expanded product catalog into PostgreSQL."""
    create_tables()
    session = get_db_session()
    if session is None:
        raise RuntimeError("Could not establish database connection.")

    stats = {
        "categories_created": 0,
        "categories_reused": 0,
        "products_created": 0,
        "products_skipped_existing": 0,
        "total_catalog_products": 0,
    }

    try:
        # 1. Seed or resolve categories
        category_map = {}
        for cat_data in CATEGORIES_DATA:
            existing_cat = session.query(Category).filter(Category.name == cat_data["name"]).first()
            if existing_cat:
                category_map[cat_data["name"]] = existing_cat
                stats["categories_reused"] += 1
            else:
                new_cat = Category(name=cat_data["name"], description=cat_data["description"])
                session.add(new_cat)
                session.flush()
                category_map[cat_data["name"]] = new_cat
                stats["categories_created"] += 1

        # Also map any other pre-existing categories in the database
        all_existing_categories = session.query(Category).all()
        for cat in all_existing_categories:
            if cat.name not in category_map:
                category_map[cat.name] = cat

        session.commit()

        # 2. Seed products idempotently by slug
        for prod_data in EXPANDED_PRODUCTS:
            slug = prod_data["slug"]
            existing_product = session.query(Product).filter(Product.slug == slug).first()
            if existing_product:
                stats["products_skipped_existing"] += 1
                continue

            product = Product(
                slug=slug,
                product_type=prod_data["product_type"],
                product_name=prod_data["product_name"],
                price=prod_data["price"],
                sale_price=prod_data.get("sale_price"),
                blurb=prod_data.get("blurb"),
                description=prod_data.get("description"),
                image_url=prod_data.get("image_url"),
            )

            # Associate categories
            for cat_name in prod_data.get("categories", []):
                if cat_name in category_map:
                    product.categories.append(category_map[cat_name])

            session.add(product)
            session.flush()

            # Associate size / variant stock
            for size_name, qty in prod_data.get("sizes", []):
                ps = ProductSize(
                    product_id=product.id,
                    size=size_name,
                    stock_quantity=qty,
                )
                session.add(ps)

            stats["products_created"] += 1

        session.commit()

        # Final total
        stats["total_catalog_products"] = session.query(Product).count()

        if verbose:
            print("\n[ShopMate AI] Expanded Catalog Seeding Summary:")
            print(f"  - New Categories Created: {stats['categories_created']}")
            print(f"  - Existing Categories Reused: {stats['categories_reused']}")
            print(f"  - New Products Seeded: {stats['products_created']}")
            print(f"  - Existing Products Skipped: {stats['products_skipped_existing']}")
            print(f"  - Total Products in Database: {stats['total_catalog_products']}")

        return stats

    except Exception as e:
        session.rollback()
        if verbose:
            print(f"[Error] Failed to seed expanded catalog: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_expanded_catalog(verbose=True)
