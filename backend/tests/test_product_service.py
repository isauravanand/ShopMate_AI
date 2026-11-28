import pytest
from unittest.mock import MagicMock
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.services.product_service import Product_Service, map_product_to_response
from app.models.sqlalchemy.product import Product
from app.schemas.product_schemas import ProductBase, ProductResponse, CategoryBase, ProductSizeBase

def test_product_service_get_products_pagination_offset_limit():
    """Verify that Product_Service.get_products applies offset and limit correctly."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.offset.return_value = mock_query
    mock_query.limit.return_value = mock_query
    mock_query.all.return_value = []

    # Page 2, Limit 5 -> offset should be 10, limit should be 5
    result = Product_Service.get_products(mock_db, page=2, limit=5)
    assert result == []
    mock_db.query.assert_called_once_with(Product)
    mock_query.offset.assert_called_once_with(10)
    mock_query.limit.assert_called_once_with(5)

def test_product_service_invalid_pagination_parameters():
    """Verify that negative page index or non-positive limit raises HTTPException 400."""
    mock_db = MagicMock(spec=Session)

    with pytest.raises(HTTPException) as exc_info_page:
        Product_Service.get_products(mock_db, page=-1, limit=10)
    assert exc_info_page.value.status_code == 400
    assert "Page index cannot be negative" in exc_info_page.value.detail

    with pytest.raises(HTTPException) as exc_info_limit:
        Product_Service.get_products(mock_db, page=0, limit=0)
    assert exc_info_limit.value.status_code == 400
    assert "Limit must be a positive integer" in exc_info_limit.value.detail

    with pytest.raises(HTTPException) as exc_info_neg_limit:
        Product_Service.get_products(mock_db, page=0, limit=-5)
    assert exc_info_neg_limit.value.status_code == 400

def test_product_service_get_product_by_slug():
    """Verify that Product_Service.get_product queries by slug using provided session."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query

    mock_product = Product(
        id=1,
        slug="test-item",
        product_name="Test Item",
        product_type="Shoes",
        price=99.0,
        sale_price=None,
        blurb="Blurb",
        description="Desc",
        image_url=None
    )
    mock_query.first.return_value = mock_product

    result = Product_Service.get_product(mock_db, product_slug="test-item")
    assert result.slug == "test-item"
    mock_db.query.assert_called_once_with(Product)

def test_product_service_get_product_not_found():
    """Verify get_product raises 404 when product slug is not found."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query
    mock_query.first.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        Product_Service.get_product(mock_db, product_slug="nonexistent-slug")
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Product not found"

def test_product_service_update_product_by_slug():
    """Verify that Product_Service.update_product updates attributes and commits using slug."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query

    mock_product = Product(
        id=1,
        slug="test-item",
        product_name="Old Name",
        product_type="Shoes",
        price=99.0,
        sale_price=None,
        blurb="Blurb",
        description="Desc",
        image_url=None
    )
    mock_product.categories = []
    mock_product.sizes = []
    mock_query.first.return_value = mock_product

    update_payload = ProductBase(
        slug="test-item",
        product_name="New Name",
        product_type="Shoes",
        price=89.99
    )

    result = Product_Service.update_product(mock_db, "test-item", update_payload)
    assert mock_product.product_name == "New Name"
    assert result["product_name"] == "New Name"
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(mock_product)

def test_product_service_update_nonexistent_product():
    """Verify update_product returns empty dict when product slug is not found."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query
    mock_query.first.return_value = None

    update_payload = ProductBase(
        slug="missing",
        product_name="Missing",
        product_type="Shoes",
        price=50.0
    )
    result = Product_Service.update_product(mock_db, "missing", update_payload)
    assert result == {}
    mock_db.commit.assert_not_called()

def test_product_service_delete_product_by_slug():
    """Verify that Product_Service.delete_product deletes record using slug."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query

    mock_product = Product(id=1, slug="delete-me")
    mock_query.first.return_value = mock_product

    success = Product_Service.delete_product(mock_db, "delete-me")
    assert success is True
    mock_db.delete.assert_called_once_with(mock_product)
    mock_db.commit.assert_called_once()

def test_product_service_delete_nonexistent_product():
    """Verify delete_product returns False when product is not found."""
    mock_db = MagicMock(spec=Session)
    mock_query = MagicMock()
    mock_db.query.return_value = mock_query
    mock_query.filter.return_value = mock_query
    mock_query.first.return_value = None

    success = Product_Service.delete_product(mock_db, "nonexistent")
    assert success is False
    mock_db.delete.assert_not_called()

def test_product_response_serialization_without_synthetic_created_at():
    """Verify that ProductResponse serializes accurately with created_at=None when model lacks timestamp."""
    product = Product(
        id=42,
        slug="no-timestamp-item",
        product_name="No Timestamp Item",
        product_type="Accessories",
        price=29.99,
        sale_price=None,
        blurb="Test blurb",
        description="Test desc",
        image_url=None
    )
    product.categories = []
    product.sizes = []

    response = map_product_to_response(product)
    assert response.id == 42
    assert response.slug == "no-timestamp-item"
    assert response.created_at is None  # Accurately reflects existing data model without synthetic timestamps
    data = response.model_dump()
    assert data["created_at"] is None
    assert data["price"] == 29.99
