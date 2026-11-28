from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.sqlalchemy.user import User
from app.services.user_service import UserServices
from app.services.cart_service import CartService
from app.schemas.cart_schemas import (
    CartItemAdd,
    CartItemUpdate,
    CartResponse
)

cart_router = APIRouter(prefix="/cart", tags=["Cart"])


@cart_router.get("", response_model=CartResponse, status_code=status.HTTP_200_OK)
def get_authenticated_cart(
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve the shopping cart belonging strictly to the currently authenticated user."""
    return CartService.get_cart(db, current_user.uuid)


@cart_router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
def add_item_to_cart(
    item_data: CartItemAdd,
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """Add a product item to the authenticated user's cart with size and stock validation."""
    return CartService.add_item_to_cart(db, current_user.uuid, item_data)


@cart_router.patch("/items/{item_id}", response_model=CartResponse, status_code=status.HTTP_200_OK)
@cart_router.put("/items/{item_id}", response_model=CartResponse, status_code=status.HTTP_200_OK)
def update_cart_item(
    update_data: CartItemUpdate,
    item_id: int = Path(..., description="ID of the cart item to update", ge=1),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """Update item quantity in the cart. Rejects updates if the item does not belong to the user."""
    return CartService.update_cart_item_quantity(db, current_user.uuid, item_id, update_data.quantity)


@cart_router.delete("/items/{item_id}", response_model=CartResponse, status_code=status.HTTP_200_OK)
def remove_cart_item(
    item_id: int = Path(..., description="ID of the cart item to remove", ge=1),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """Remove a specific item from the cart. Returns 404 if the item belongs to another user."""
    return CartService.remove_cart_item(db, current_user.uuid, item_id)


@cart_router.delete("", response_model=CartResponse, status_code=status.HTTP_200_OK)
def clear_cart(
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """Remove all items from the authenticated user's cart."""
    return CartService.clear_cart(db, current_user.uuid)
