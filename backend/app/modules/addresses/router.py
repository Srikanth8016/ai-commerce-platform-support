"""FastAPI router for saved customer addresses."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.addresses.schemas import (
    AddressCreateRequest,
    AddressListResponse,
    AddressResponse,
    AddressUpdateRequest,
)
from app.modules.addresses.service import AddressService
from app.modules.auth.dependencies import require_authenticated_user
from app.modules.users.models import User

router = APIRouter(prefix="/addresses", tags=["Addresses"])


def get_address_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AddressService:
    """Provide an AddressService bound to the current request session."""
    return AddressService(session)


@router.get("", response_model=AddressListResponse)
async def list_my_addresses(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AddressService, Depends(get_address_service)],
) -> AddressListResponse:
    """List saved addresses belonging to the authenticated customer."""
    items = await service.list_addresses(current_user.id)
    return AddressListResponse(
        items=[AddressResponse.model_validate(item) for item in items],
        total=len(items),
    )


@router.post(
    "",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_my_address(
    payload: AddressCreateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AddressService, Depends(get_address_service)],
) -> AddressResponse:
    """Create a new saved address for the authenticated customer."""
    address = await service.create_address(current_user.id, payload)
    return AddressResponse.model_validate(address)


@router.patch("/{address_id}", response_model=AddressResponse)
async def update_my_address(
    address_id: uuid.UUID,
    payload: AddressUpdateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AddressService, Depends(get_address_service)],
) -> AddressResponse:
    """Update an owned saved address."""
    address = await service.update_address(current_user.id, address_id, payload)
    return AddressResponse.model_validate(address)


@router.post("/{address_id}/default", response_model=AddressResponse)
async def set_default_shipping_address(
    address_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AddressService, Depends(get_address_service)],
) -> AddressResponse:
    """Set an owned saved address as the default shipping address."""
    address = await service.set_default_shipping(current_user.id, address_id)
    return AddressResponse.model_validate(address)


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_address(
    address_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AddressService, Depends(get_address_service)],
) -> None:
    """Delete an owned saved address."""
    await service.delete_address(current_user.id, address_id)
