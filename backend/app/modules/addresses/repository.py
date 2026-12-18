"""Async SQLAlchemy repository for saved customer addresses."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.addresses.models import CustomerAddress


class AddressRepository:
    """Data access layer for CustomerAddress records."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(self, user_id: uuid.UUID) -> list[CustomerAddress]:
        stmt = (
            select(CustomerAddress)
            .where(CustomerAddress.user_id == user_id)
            .order_by(
                CustomerAddress.is_default_shipping.desc(),
                CustomerAddress.created_at.desc(),
            )
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_by_id(self, address_id: uuid.UUID) -> CustomerAddress | None:
        stmt = select(CustomerAddress).where(CustomerAddress.id == address_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def clear_default_shipping(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(CustomerAddress)
            .where(
                CustomerAddress.user_id == user_id,
                CustomerAddress.is_default_shipping.is_(True),
            )
            .values(is_default_shipping=False)
        )
        await self._session.execute(stmt)

    async def clear_default_billing(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(CustomerAddress)
            .where(
                CustomerAddress.user_id == user_id,
                CustomerAddress.is_default_billing.is_(True),
            )
            .values(is_default_billing=False)
        )
        await self._session.execute(stmt)

    async def add(self, address: CustomerAddress) -> CustomerAddress:
        self._session.add(address)
        await self._session.flush()
        return address

    async def save(self, address: CustomerAddress) -> CustomerAddress:
        self._session.add(address)
        await self._session.flush()
        return address

    async def delete(self, address: CustomerAddress) -> None:
        await self._session.delete(address)
        await self._session.flush()
