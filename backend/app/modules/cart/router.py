"""Versioned HTTP endpoints for persistent customer/guest shopping carts."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.database import get_db_session
from app.core.exceptions import UnauthorizedError
from app.modules.auth.dependencies import (
    get_optional_current_user,
    get_request_settings,
    require_authenticated_user,
)
from app.modules.cart.schemas import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartMergeRequest,
    CartMergeResponse,
    CartResponse,
    CartSummaryResponse,
)
from app.modules.cart.security import (
    GUEST_CART_COOKIE_NAME,
    GUEST_CART_HEADER_NAME,
    GUEST_CART_TTL_DAYS,
)
from app.modules.cart.service import CartService
from app.modules.users.models import User

router = APIRouter(prefix="/cart", tags=["cart"])


def get_cart_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CartService:
    """Provide CartService bound to the current request session."""
    return CartService(session)


def _extract_guest_token(request: Request) -> str | None:
    header_token = request.headers.get(GUEST_CART_HEADER_NAME, "").strip()
    if header_token:
        return header_token
    cookie_token = request.cookies.get(GUEST_CART_COOKIE_NAME, "").strip()
    return cookie_token or None


def _set_guest_cookie_if_issued(
    response: Response,
    cart_response: CartResponse,
    settings: Settings,
) -> None:
    if cart_response.issued_guest_token:
        response.set_cookie(
            key=GUEST_CART_COOKIE_NAME,
            value=cart_response.issued_guest_token,
            httponly=True,
            secure=settings.APP_ENV == "production",
            samesite="lax",
            max_age=GUEST_CART_TTL_DAYS * 86400,
            path="/",
        )


@router.get(
    "",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve current active cart (customer or guest)",
)
async def get_cart(
    request: Request,
    response: Response,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    settings: Annotated[Settings, Depends(get_request_settings)],
) -> CartResponse:
    """Retrieve the active cart, issuing a guest token/cookie if unauthenticated."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    cart = await service.get_cart(
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )
    _set_guest_cookie_if_issued(response, cart, settings)
    return cart


@router.post(
    "/items",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Add a product or variant to the cart",
    responses={
        400: {"description": "Inactive product or invalid variant"},
        409: {"description": "Insufficient stock or currency mismatch"},
    },
)
async def add_cart_item(
    request: Request,
    response: Response,
    payload: CartItemAddRequest,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    settings: Annotated[Settings, Depends(get_request_settings)],
) -> CartResponse:
    """Add an item to the active cart without reserving inventory."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    cart = await service.add_item(
        payload,
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )
    _set_guest_cookie_if_issued(response, cart, settings)
    return cart


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Update cart item quantity",
    responses={401: {"description": "Unauthorized"}, 404: {"description": "Item not found"}},
)
async def update_cart_item(
    item_id: uuid.UUID,
    payload: CartItemUpdateRequest,
    request: Request,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CartResponse:
    """Update item quantity after revalidating stock and pricing."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    return await service.update_item(
        item_id,
        payload,
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove item from cart",
)
async def remove_cart_item(
    item_id: uuid.UUID,
    request: Request,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CartResponse:
    """Remove an item from the owning active cart."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    return await service.remove_item(
        item_id,
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )


@router.delete(
    "",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear all items from the cart",
)
async def clear_cart(
    request: Request,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CartResponse:
    """Remove all items from the owning active cart."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    return await service.clear_cart(
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )


@router.get(
    "/summary",
    response_model=CartSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get cart subtotal, item count, and availability summary",
)
async def get_cart_summary(
    request: Request,
    service: Annotated[CartService, Depends(get_cart_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CartSummaryResponse:
    """Return lightweight cart summary with Decimal subtotal."""
    guest_token = None if current_user is not None else _extract_guest_token(request)
    return await service.get_summary(
        user_id=current_user.id if current_user is not None else None,
        guest_token=guest_token,
    )


@router.post(
    "/merge",
    response_model=CartMergeResponse,
    status_code=status.HTTP_200_OK,
    summary="Merge guest cart into authenticated customer cart",
    responses={401: {"description": "Authentication or valid guest token required"}},
)
async def merge_guest_cart(
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[CartService, Depends(get_cart_service)],
    payload: CartMergeRequest | None = None,
) -> CartMergeResponse:
    """Idempotently merge a guest cart into the authenticated customer's cart."""
    guest_token = (
        payload.guest_token
        if payload is not None and payload.guest_token
        else _extract_guest_token(request)
    )
    if not guest_token:
        raise UnauthorizedError("Guest cart token is required to merge.")

    result = await service.merge_guest_cart(user_id=current_user.id, guest_token=guest_token)
    response.delete_cookie(key=GUEST_CART_COOKIE_NAME, path="/")
    return result
