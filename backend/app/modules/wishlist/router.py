"""Versioned HTTP endpoints for authenticated customer wishlists."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user
from app.modules.users.models import User
from app.modules.wishlist.schemas import (
    WishlistContainsResponse,
    WishlistCreateRequest,
    WishlistItemAddRequest,
    WishlistItemResponse,
    WishlistResponse,
)
from app.modules.wishlist.service import WishlistService

router = APIRouter(prefix="/wishlist", tags=["wishlist"])


def get_wishlist_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WishlistService:
    """Provide WishlistService bound to the current request session."""
    return WishlistService(session)


@router.get(
    "",
    response_model=WishlistResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve default customer wishlist",
    responses={401: {"description": "Authentication required"}},
)
async def get_default_wishlist(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistResponse:
    """Get or initialize the authenticated customer's default wishlist."""
    return await service.get_default_wishlist(current_user.id)


@router.post(
    "/items",
    response_model=WishlistResponse,
    status_code=status.HTTP_200_OK,
    summary="Save product or variant to wishlist",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Product or wishlist not found"},
        409: {"description": "Item already saved in wishlist"},
    },
)
async def add_wishlist_item(
    payload: WishlistItemAddRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistResponse:
    """Save a product or variant to the customer's wishlist."""
    return await service.add_item(current_user.id, payload)


@router.delete(
    "/items/{item_id}",
    response_model=WishlistResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove item from wishlist",
)
async def remove_wishlist_item(
    item_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistResponse:
    """Remove an item from a wishlist owned by the authenticated customer."""
    return await service.remove_item(current_user.id, item_id)


@router.delete(
    "",
    response_model=WishlistResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear default wishlist",
)
async def clear_default_wishlist(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistResponse:
    """Clear all saved items from the customer's default wishlist."""
    return await service.clear_default_wishlist(current_user.id)


@router.get(
    "/items",
    response_model=list[WishlistItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List saved items in default wishlist",
)
async def list_wishlist_items(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> list[WishlistItemResponse]:
    """List saved products with live pricing and stock metadata."""
    return await service.list_default_items(current_user.id)


@router.get(
    "/contains/{product_id}",
    response_model=WishlistContainsResponse,
    status_code=status.HTTP_200_OK,
    summary="Check whether a product is saved in any wishlist",
)
async def check_wishlist_contains(
    product_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistContainsResponse:
    """Check if product_id is saved in any of the customer's wishlists."""
    return await service.contains_product(current_user.id, product_id)


@router.post(
    "/lists",
    response_model=WishlistResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a named wishlist",
)
async def create_named_wishlist(
    payload: WishlistCreateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> WishlistResponse:
    """Create an additional named wishlist for the authenticated customer."""
    return await service.create_named_wishlist(current_user.id, payload)


@router.get(
    "/lists",
    response_model=list[WishlistResponse],
    status_code=status.HTTP_200_OK,
    summary="List all customer wishlists",
)
async def list_customer_wishlists(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[WishlistService, Depends(get_wishlist_service)],
) -> list[WishlistResponse]:
    """Return all wishlists owned by the authenticated customer."""
    return await service.list_wishlists(current_user.id)
