import pytest
from fastapi.testclient import TestClient
from app.app import app
from app.db import get_db
from app.models.sqlalchemy.product import Product

@pytest.fixture
def client():
    return TestClient(app)

def test_product_listing_default_pagination(client):
    """Verify that GET /products defaults to limit=10 and page=0."""
    response = client.get("/products")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 10
    if len(data) > 0:
        first = data[0]
        assert "slug" in first
        assert "product_name" in first
        assert "price" in first

def test_product_listing_custom_pagination(client):
    """Verify that GET /products respects custom page and limit parameters."""
    response = client.get("/products?page=0&limit=2")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 2

def test_product_listing_invalid_negative_page(client):
    """Verify that GET /products?page=-1 is rejected with 422 Unprocessable Entity."""
    response = client.get("/products?page=-1")
    assert response.status_code == 422

def test_product_listing_invalid_zero_limit(client):
    """Verify that GET /products?limit=0 is rejected with 422 Unprocessable Entity."""
    response = client.get("/products?limit=0")
    assert response.status_code == 422

def test_product_listing_invalid_negative_limit(client):
    """Verify that GET /products?limit=-5 is rejected with 422 Unprocessable Entity."""
    response = client.get("/products?limit=-5")
    assert response.status_code == 422

def test_product_detail_endpoint_valid_slug(client):
    """Verify that GET /products/{product_slug} returns HTTP 200 for an existing product."""
    list_response = client.get("/products?limit=1")
    assert list_response.status_code == 200
    products = list_response.json()
    
    if len(products) > 0:
        test_slug = products[0]["slug"]
        detail_response = client.get(f"/products/{test_slug}")
        assert detail_response.status_code == 200
        product_data = detail_response.json()
        assert product_data["slug"] == test_slug
        assert "product_name" in product_data
        assert "price" in product_data

def test_product_detail_endpoint_nonexistent_slug(client):
    """Verify that GET /products/{slug} returns HTTP 404 when product is not found."""
    response = client.get("/products/non-existent-sample-slug-99999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"

def test_redundant_cart_stub_removed(client):
    """Verify that the broken /product/{slug}/cart stub is removed and returns 404/405 rather than 500 NameError."""
    response = client.post("/product/test-slug/cart")
    assert response.status_code in [404, 405]

def test_dependency_override_isolation(client):
    """Verify that FastAPI dependency_overrides[get_db] allows isolated mocking of database session."""
    from unittest.mock import MagicMock
    from sqlalchemy.orm import Session

    mock_session = MagicMock(spec=Session)
    mock_product = Product(
        id=999,
        slug="mocked-test-product",
        product_name="Mocked Test Product",
        product_type="Test",
        price=49.99,
        sale_price=None,
        blurb="Test blurb",
        description="Test description",
        image_url=None
    )

    mock_query = MagicMock()
    mock_session.query.return_value = mock_query
    mock_query.offset.return_value = mock_query
    mock_query.limit.return_value = mock_query
    mock_query.all.return_value = [mock_product]

    def override_get_db():
        yield mock_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get("/products?page=0&limit=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["slug"] == "mocked-test-product"
        mock_session.query.assert_called_once_with(Product)
    finally:
        app.dependency_overrides.clear()
