"""Business service for saved customer addresses."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.addresses.models import CustomerAddress
from app.modules.addresses.repository import AddressRepository
from app.modules.addresses.schemas import AddressCreateRequest, AddressUpdateRequest


class AddressService:
    """Manages saved shipping/billing addresses with ownership and default guarantees."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = AddressRepository(session)

    async def list_addresses(self, user_id: uuid.UUID) -> list[CustomerAddress]:
        """List all saved addresses owned by the authenticated user."""
        return await self._repo.list_for_user(user_id)

    async def create_address(
        self,
        user_id: uuid.UUID,
        payload: AddressCreateRequest,
    ) -> CustomerAddress:
        """Create a saved address, clearing existing defaults if requested."""
        existing = await self._repo.list_for_user(user_id)
        is_default_shipping = payload.is_default_shipping or len(existing) == 0
        is_default_billing = payload.is_default_billing

        if is_default_shipping:
            await self._repo.clear_default_shipping(user_id)
        if is_default_billing:
            await self._repo.clear_default_billing(user_id)

        address = CustomerAddress(
            user_id=user_id,
            label=payload.label.strip(),
            full_name=payload.full_name.strip(),
            phone_number=payload.phone_number.strip() if payload.phone_number else None,
            line1=payload.line1.strip(),
            line2=payload.line2.strip() if payload.line2 else None,
            city=payload.city.strip(),
            state=payload.state.strip(),
            postal_code=payload.postal_code.strip(),
            country=payload.country.strip().upper(),
            is_default_shipping=is_default_shipping,
            is_default_billing=is_default_billing,
        )
        await self._repo.add(address)
        await self._session.commit()
        return address

    async def update_address(
        self,
        user_id: uuid.UUID,
        address_id: uuid.UUID,
        payload: AddressUpdateRequest,
    ) -> CustomerAddress:
        """Update an owned address and maintain single-default invariants."""
        address = await self._repo.get_by_id(address_id)
        if address is None or address.user_id != user_id:
            raise NotFoundError("Address not found.")

        fields = payload.model_fields_set
        if payload.is_default_shipping is True:
            await self._repo.clear_default_shipping(user_id)
        if payload.is_default_billing is True:
            await self._repo.clear_default_billing(user_id)

        for field in (
            "label",
            "full_name",
            "phone_number",
            "line1",
            "line2",
            "city",
            "state",
            "postal_code",
            "is_default_shipping",
            "is_default_billing",
        ):
            if field in fields:
                val = getattr(payload, field)
                if isinstance(val, str):
                    val = val.strip()
                setattr(address, field, val)
        if "country" in fields and payload.country is not None:
            address.country = payload.country.strip().upper()

        await self._repo.save(address)
        await self._session.commit()
        return address

    async def set_default_shipping(
        self,
        user_id: uuid.UUID,
        address_id: uuid.UUID,
    ) -> CustomerAddress:
        """Mark an owned address as the default shipping address."""
        address = await self._repo.get_by_id(address_id)
        if address is None or address.user_id != user_id:
            raise NotFoundError("Address not found.")
        await self._repo.clear_default_shipping(user_id)
        address.is_default_shipping = True
        await self._repo.save(address)
        await self._session.commit()
        return address

    async def delete_address(
        self,
        user_id: uuid.UUID,
        address_id: uuid.UUID,
    ) -> None:
        """Delete an owned saved address."""
        address = await self._repo.get_by_id(address_id)
        if address is None or address.user_id != user_id:
            raise NotFoundError("Address not found.")
        await self._repo.delete(address)
        await self._session.commit()
