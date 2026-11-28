from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

class CategoryBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str = Field(..., json_schema_extra={"example": "Electronics"})

class ProductSizeBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    size: str = Field(..., json_schema_extra={"example": "Medium"})
    stock_quantity: int = Field(..., description="The quantity of this size in stock", json_schema_extra={"example": 100})

class ProductBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[int] = Field(None, description="Product ID", json_schema_extra={"example": 1})
    slug: str = Field(..., json_schema_extra={"example": "unique-product-slug-1234"})
    product_type: str = Field(..., json_schema_extra={"example": "Accessory"})
    product_name: str = Field(..., json_schema_extra={"example": "Stylish Sunglasses"})
    price: float = Field(..., gt=0, json_schema_extra={"example": 19.99})
    blurb: Optional[str] = Field(None, json_schema_extra={"example": "A short description of the product"})
    description: Optional[str] = Field(None, json_schema_extra={"example": "A detailed description of the product"})
    image_url: Optional[str] = Field(None, json_schema_extra={"example": "http://example.com/image.png"})
    sale_price: Optional[float] = Field(None, gt=0, json_schema_extra={"example": 9.99})
    sizes: Optional[List[ProductSizeBase]] = None
    specifications: Optional[Dict[str, Any]] = Field(None, description="Structured category specifications")

class ProductCreate(ProductBase):
    pass

class ProductUpdate(ProductBase):
    price: Optional[float] = Field(None, gt=0, json_schema_extra={"example": 19.99})

    @field_validator('price')
    @classmethod
    def check_price(cls, v):
        if v is not None and v <= 0:
            raise ValueError("Price must be greater than zero.")
        return v

class ProductResponse(ProductBase):
    model_config = ConfigDict(from_attributes=True)
    id: int = Field(..., json_schema_extra={"example": 1})
    created_at: Optional[datetime] = Field(None)
    # Relationships
    categories: List[CategoryBase] = []
    sizes: List[ProductSizeBase] = []

class ProductListResponse(BaseModel):
    products: List[ProductResponse]

class CategoryResponse(CategoryBase):
    id: int = Field(..., json_schema_extra={"example": 1})

class ProductSizeResponse(ProductSizeBase):
    size_id: int = Field(..., json_schema_extra={"example": 1})
