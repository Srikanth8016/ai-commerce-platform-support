"""Unit tests for saved addresses, password change, and account deletion."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.core.exceptions import BadRequestError, NotFoundError, UnauthorizedError
from app.main import create_app
from app.modules.addresses.models import CustomerAddress
from app.modules.addresses.schemas import AddressCreateRequest, AddressUpdateRequest
from app.modules.addresses.service import AddressService
from app.modules.auth.schemas import ChangePasswordRequest, DeleteAccountRequest
from app.modules.auth.security import hash_password, verify_password
from app.modules.auth.service import AuthService


class _InMemoryAddressRepo:
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, CustomerAddress] = {}

    async def list_for_user(self, user_id: uuid.UUID) -> list[CustomerAddress]:
        return [r for r in self.rows.values() if r.user_id == user_id]

    async def get_by_id(self, address_id: uuid.UUID) -> CustomerAddress | None:
        return self.rows.get(address_id)

    async def clear_default_shipping(self, user_id: uuid.UUID) -> None:
        for row in self.rows.values():
            if row.user_id == user_id:
                row.is_default_shipping = False

    async def clear_default_billing(self, user_id: uuid.UUID) -> None:
        for row in self.rows.values():
            if row.user_id == user_id:
                row.is_default_billing = False

    async def add(self, address: CustomerAddress) -> CustomerAddress:
        now = datetime.now(UTC)
        address.id = address.id or uuid.uuid4()
        address.created_at = address.created_at or now
        address.updated_at = address.updated_at or now
        self.rows[address.id] = address
        return address

    async def save(self, address: CustomerAddress) -> CustomerAddress:
        address.updated_at = datetime.now(UTC)
        self.rows[address.id] = address
        return address

    async def delete(self, address: CustomerAddress) -> None:
        self.rows.pop(address.id, None)


@pytest.mark.asyncio
async def test_address_service_crud_defaults_and_idor() -> None:
    session = AsyncMock()
    service = AddressService(session)
    service._repo = _InMemoryAddressRepo()  # type: ignore[assignment]

    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()

    first = await service.create_address(
        owner_id,
        AddressCreateRequest(
            label="Home",
            full_name="Asha Patel",
            line1="100 Market St",
            city="San Francisco",
            state="CA",
            postal_code="94105",
            country="us",
        ),
    )
    assert first.is_default_shipping is True
    assert first.country == "US"

    second = await service.create_address(
        owner_id,
        AddressCreateRequest(
            label="Work",
            full_name="Asha Patel",
            line1="200 Mission St",
            city="San Francisco",
            state="CA",
            postal_code="94105",
            is_default_shipping=True,
        ),
    )
    assert second.is_default_shipping is True
    assert first.is_default_shipping is False

    # IDOR check
    with pytest.raises(NotFoundError):
        await service.update_address(
            other_id, first.id, AddressUpdateRequest(label="Hijack")
        )
    with pytest.raises(NotFoundError):
        await service.delete_address(other_id, first.id)

    updated = await service.update_address(
        owner_id, first.id, AddressUpdateRequest(label="Parents")
    )
    assert updated.label == "Parents"

    await service.delete_address(owner_id, first.id)
    assert len(await service.list_addresses(owner_id)) == 1


@pytest.mark.asyncio
async def test_auth_change_password_and_delete_account() -> None:
    session = AsyncMock()
    service = AuthService(session, Settings())
    service._tokens = SimpleNamespace(revoke_all_for_user=AsyncMock(return_value=2))  # type: ignore[assignment]

    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="asha@example.com",
        password_hash=hash_password("OldStr0ng!Pass#2026"),
        first_name="Asha",
        last_name="Patel",
        phone_number="+14155550199",
        is_active=True,
        is_verified=True,
    )

    with pytest.raises(UnauthorizedError):
        await service.change_password(
            user,  # type: ignore[arg-type]
            ChangePasswordRequest(
                current_password="WrongPassword1!",
                new_password="NewStr0ng!Pass#2026",
            ),
        )

    with pytest.raises(BadRequestError):
        await service.change_password(
            user,  # type: ignore[arg-type]
            ChangePasswordRequest(
                current_password="OldStr0ng!Pass#2026",
                new_password="OldStr0ng!Pass#2026",
            ),
        )

    await service.change_password(
        user,  # type: ignore[arg-type]
        ChangePasswordRequest(
            current_password="OldStr0ng!Pass#2026",
            new_password="NewStr0ng!Pass#2026",
        ),
    )
    assert verify_password("NewStr0ng!Pass#2026", user.password_hash)
    service._tokens.revoke_all_for_user.assert_awaited_once_with(user.id)

    with pytest.raises(UnauthorizedError):
        await service.delete_account(
            user,  # type: ignore[arg-type]
            DeleteAccountRequest(password="WrongPassword1!"),
        )

    await service.delete_account(
        user,  # type: ignore[arg-type]
        DeleteAccountRequest(password="NewStr0ng!Pass#2026"),
    )
    assert user.is_active is False
    assert user.email == f"deleted-{user.id}@deleted.local"
    assert user.first_name == "Deleted"
    assert user.phone_number is None


def test_address_and_auth_routes_registered() -> None:
    app = create_app()
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/addresses" in paths
    assert "/api/v1/addresses/{address_id}" in paths
    assert "/api/v1/addresses/{address_id}/default" in paths
    assert "/api/v1/auth/change-password" in paths
    assert "/api/v1/auth/me" in paths
