from typing import Optional, List
from fastapi import APIRouter, Depends, Header, Query, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.sqlalchemy.user import User
from app.services.user_service import UserServices
from app.services.order_service import OrderService
from app.schemas.order_schemas import (
    AddressCreate,
    AddressResponse,
    CheckoutPreviewResponse,
    OrderCreateRequest,
    OrderResponse,
    OrderListResponse,
)

order_router = APIRouter(prefix="/orders", tags=["Orders & Checkout"])


@order_router.post(
    "/checkout/preview",
    response_model=CheckoutPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview checkout calculations and validate inventory & price updates"
)
def checkout_preview(
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Validate the user's server-side cart against current catalog prices and inventory.
    Returns subtotal, shipping charge, taxes, discounts, final total, and item warnings.
    """
    return OrderService.checkout_preview(db, current_user.uuid)


@order_router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new order from current cart"
)
def create_order(
    order_data: OrderCreateRequest,
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Atomically places an order:
    - Locks inventory rows with SELECT ... FOR UPDATE.
    - Recalculates all prices and totals on the backend.
    - Decrements stock only upon success.
    - Clears the user's cart.
    - Respects idempotency keys to avoid duplicate orders.
    """
    return OrderService.create_order(
        db=db,
        user_uuid=current_user.uuid,
        order_data=order_data,
        idempotency_key_header=x_idempotency_key
    )


@order_router.get(
    "",
    response_model=OrderListResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve paginated order history for current user"
)
def get_user_orders(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns the paginated list of orders placed by the authenticated user.
    Strictly isolated to prevent unauthorized access across accounts.
    """
    return OrderService.get_user_orders(db, current_user.uuid, page=page, size=size)


@order_router.get(
    "/addresses",
    response_model=List[AddressResponse],
    status_code=status.HTTP_200_OK,
    summary="List saved customer shipping addresses"
)
def list_shipping_addresses(
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    return OrderService.get_user_addresses(db, current_user.uuid)


@order_router.post(
    "/addresses",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a new shipping address"
)
def create_shipping_address(
    data: AddressCreate,
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    return OrderService.create_user_address(db, current_user.uuid, data)


@order_router.delete(
    "/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved shipping address"
)
def delete_shipping_address(
    address_id: int = Path(..., ge=1),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    OrderService.delete_user_address(db, current_user.uuid, address_id)
    return None


@order_router.get(
    "/{order_id}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Get single order details by id, uuid, or order number"
)
def get_order_details(
    order_id: str = Path(..., description="Order ID, UUID, or Order Number"),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Fetch comprehensive details for a specific order.
    Returns 404 if the order does not exist or does not belong to the user.
    """
    return OrderService.get_order_by_identifier(db, current_user.uuid, order_id)


@order_router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a pending or processing order and restore inventory"
)
def cancel_order(
    order_id: str = Path(..., description="Order ID, UUID, or Order Number"),
    current_user: User = Depends(UserServices.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Cancels an order if it is in PENDING or PROCESSING state, and restores inventory quantities.
    """
    return OrderService.cancel_order(db, current_user.uuid, order_id)
