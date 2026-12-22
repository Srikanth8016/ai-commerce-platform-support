"""Unit tests for Phase 9.1.1 Admin Customers & Users Directory and Account Management."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import Settings
from app.core.database import get_db_session
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from app.modules.customers.router import get_customer_directory_service
from app.modules.customers.schemas import (
    CustomerOrderSummary,
    CustomerSupportSummary,
)
from app.modules.customers.service import CustomerDirectoryService
from app.modules.users.constants import PermissionName, RoleName
from app.modules.users.models import AccountStatus, UserAccountStatusHistory


def _make_fake_user(
    *,
    user_id: uuid.UUID | None = None,
    email: str = "customer@example.com",
    first_name: str = "Asha",
    last_name: str = "Patel",
    roles: tuple[str, ...] = (RoleName.CUSTOMER.value,),
    permissions: tuple[str, ...] = (PermissionName.PROFILE_READ.value,),
    is_active: bool = True,
    account_status: str = AccountStatus.ACTIVE.value,
) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=user_id or uuid.uuid4(),
        email=email,
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$secret_hash_should_never_leak",
        first_name=first_name,
        last_name=last_name,
        phone_number="+14155550100",
        is_active=is_active,
        is_verified=True,
        account_status=account_status,
        status_reason=None,
        status_changed_at=None,
        status_changed_by=None,
        role_names=list(roles),
        permission_names=list(permissions),
        status_history=[],
        created_at=now,
        updated_at=now,
    )


def _admin_actor() -> SimpleNamespace:
    return _make_fake_user(
        email="admin@example.com",
        first_name="Admin",
        last_name="User",
        roles=(RoleName.ADMIN.value,),
        permissions=(
            PermissionName.ADMIN_DASHBOARD_READ.value,
            PermissionName.ADMIN_USERS_MANAGE.value,
        ),
    )


def _customer_actor() -> SimpleNamespace:
    return _make_fake_user(
        email="cust@example.com",
        roles=(RoleName.CUSTOMER.value,),
        permissions=(PermissionName.PROFILE_READ.value,),
    )


class _InMemoryCustomerRepo:
    def __init__(self, users: list[SimpleNamespace], *, active_admins: int = 2) -> None:
        self.users = {u.id: u for u in users}
        self.active_admins = active_admins
        self.last_list_kwargs: dict[str, Any] = {}
        self.history: list[UserAccountStatusHistory] = []

    async def list_users(self, **kwargs: Any) -> tuple[list[SimpleNamespace], int]:
        self.last_list_kwargs = kwargs
        items = list(self.users.values())
        role = kwargs.get("role")
        if role:
            items = [u for u in items if role in u.role_names]
        status_filter = kwargs.get("status")
        if status_filter is not None:
            items = [u for u in items if u.account_status == status_filter.value]
        search = kwargs.get("search")
        if search:
            q = search.strip().lower()
            items = [
                u
                for u in items
                if q in u.email.lower()
                or q in u.first_name.lower()
                or q in u.last_name.lower()
            ]
        total = len(items)
        offset = int(kwargs.get("offset", 0))
        limit = int(kwargs.get("limit", 20))
        return items[offset : offset + limit], total

    async def get_by_id(
        self,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
        include_history: bool = False,
    ) -> SimpleNamespace | None:
        return self.users.get(user_id)

    async def get_order_counts_for_users(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        return {uid: 3 for uid in user_ids}

    async def get_ticket_counts_for_users(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        return {uid: 1 for uid in user_ids}

    async def get_order_summary(self, user_id: uuid.UUID) -> CustomerOrderSummary:
        return CustomerOrderSummary(
            total_orders=3,
            completed_orders=2,
            cancelled_orders=0,
            total_spent=Decimal("199.50"),
            last_order_at=datetime.now(UTC),
        )

    async def get_support_summary(self, user_id: uuid.UUID) -> CustomerSupportSummary:
        return CustomerSupportSummary(
            total_tickets=1,
            open_tickets=1,
            escalated_tickets=0,
            resolved_tickets=0,
            last_ticket_at=datetime.now(UTC),
        )

    async def count_active_admins(self) -> int:
        return sum(
            1
            for u in self.users.values()
            if RoleName.ADMIN.value in u.role_names
            and u.is_active
            and u.account_status == AccountStatus.ACTIVE.value
        )

    async def add_status_history(
        self, entry: UserAccountStatusHistory
    ) -> UserAccountStatusHistory:
        entry.id = uuid.uuid4()
        entry.created_at = datetime.now(UTC)
        self.history.append(entry)
        user = self.users.get(entry.user_id)
        if user is not None:
            user.status_history.append(entry)
        return entry


def _build_service(
    users: list[SimpleNamespace],
) -> tuple[CustomerDirectoryService, _InMemoryCustomerRepo, AsyncMock]:
    fake_session = AsyncMock()
    service = CustomerDirectoryService(fake_session)
    repo = _InMemoryCustomerRepo(users)
    tokens = AsyncMock()
    tokens.revoke_all_for_user = AsyncMock(return_value=2)
    service._repo = repo  # type: ignore[assignment]
    service._tokens = tokens  # type: ignore[assignment]
    return service, repo, tokens


@pytest.mark.asyncio
async def test_admin_can_list_customers_and_users_compat(test_settings: Settings) -> None:
    app = create_app(test_settings)
    admin = _admin_actor()
    c1 = _make_fake_user(email="alice@example.com", first_name="Alice", last_name="One")
    c2 = _make_fake_user(
        email="agent@example.com",
        first_name="Bob",
        last_name="Agent",
        roles=(RoleName.SUPPORT_AGENT.value,),
    )
    service, _repo, _tokens = _build_service([admin, c1, c2])

    app.dependency_overrides[get_current_user] = lambda: admin
    app.dependency_overrides[get_customer_directory_service] = lambda: service

    async def _fake_db_session() -> Any:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _fake_db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.get("/api/v1/admin/customers?limit=2&offset=0")
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 3
        assert body["limit"] == 2
        assert body["offset"] == 0
        assert body["has_more"] is True
        assert len(body["items"]) == 2
        # Sensitive fields must never be exposed
        for item in body["items"]:
            assert "password_hash" not in item
            assert "refresh_tokens" not in item

        # Compatibility /admin/users with role filter
        users_res = await client.get("/api/v1/admin/users?role=support_agent")
        assert users_res.status_code == 200
        users_body = users_res.json()
        assert users_body["total"] == 1
        assert users_body["items"][0]["email"] == "agent@example.com"


@pytest.mark.asyncio
async def test_non_admin_cannot_access_customer_directory(test_settings: Settings) -> None:
    app = create_app(test_settings)
    customer = _customer_actor()
    service, _repo, _tokens = _build_service([customer])

    app.dependency_overrides[get_customer_directory_service] = lambda: service

    async def _fake_db_session() -> Any:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _fake_db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # Unauthenticated
        unauth = await client.get("/api/v1/admin/customers")
        assert unauth.status_code == 401

        # Authenticated customer
        app.dependency_overrides[get_current_user] = lambda: customer
        forbidden = await client.get("/api/v1/admin/customers")
        assert forbidden.status_code == 403

        forbidden_users = await client.get("/api/v1/admin/users")
        assert forbidden_users.status_code == 403


@pytest.mark.asyncio
async def test_search_and_status_filters_and_detail(test_settings: Settings) -> None:
    app = create_app(test_settings)
    admin = _admin_actor()
    suspended = _make_fake_user(
        email="suspended@example.com",
        first_name="Suspended",
        last_name="User",
        is_active=False,
        account_status=AccountStatus.SUSPENDED.value,
    )
    active_cust = _make_fake_user(email="active@example.com", first_name="Active")
    service, _repo, _tokens = _build_service([admin, suspended, active_cust])

    app.dependency_overrides[get_current_user] = lambda: admin
    app.dependency_overrides[get_customer_directory_service] = lambda: service

    async def _fake_db_session() -> Any:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _fake_db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        res_search = await client.get("/api/v1/admin/customers?search=active@example.com")
        assert res_search.status_code == 200
        assert res_search.json()["total"] == 1

        res_status = await client.get("/api/v1/admin/customers?status=suspended")
        assert res_status.status_code == 200
        assert res_status.json()["total"] == 1
        assert res_status.json()["items"][0]["account_status"] == "suspended"

        detail = await client.get(f"/api/v1/admin/customers/{active_cust.id}")
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["order_summary"]["total_orders"] == 3
        assert detail_body["support_summary"]["total_tickets"] == 1
        assert "password_hash" not in detail_body

        bad_uuid = await client.get("/api/v1/admin/customers/not-a-uuid")
        assert bad_uuid.status_code == 422


@pytest.mark.asyncio
async def test_suspend_reactivate_and_last_admin_protection(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    sole_admin = _admin_actor()
    target = _make_fake_user(email="target@example.com")
    service, repo, tokens = _build_service([sole_admin, target])

    app.dependency_overrides[get_current_user] = lambda: sole_admin
    app.dependency_overrides[get_customer_directory_service] = lambda: service

    async def _fake_db_session() -> Any:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _fake_db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # Suspend customer
        susp = await client.post(
            f"/api/v1/admin/customers/{target.id}/suspend",
            json={"reason": "Fraud review"},
        )
        assert susp.status_code == 200
        assert susp.json()["account_status"] == "suspended"
        assert susp.json()["is_active"] is False
        assert susp.json()["status_changed_by"] == str(sole_admin.id)
        assert len(susp.json()["status_history"]) == 1
        tokens.revoke_all_for_user.assert_awaited_once()

        # Cannot suspend again
        dup_susp = await client.post(f"/api/v1/admin/customers/{target.id}/suspend")
        assert dup_susp.status_code == 409

        # Reactivate customer
        react = await client.post(
            f"/api/v1/admin/customers/{target.id}/reactivate",
            json={"reason": "Verified identity"},
        )
        assert react.status_code == 200
        assert react.json()["account_status"] == "active"
        assert react.json()["is_active"] is True
        assert len(react.json()["status_history"]) == 2

        # Last active administrator protection
        lockout = await client.post(
            f"/api/v1/admin/customers/{sole_admin.id}/suspend",
            json={"reason": "Accidental self-lockout"},
        )
        assert lockout.status_code == 409
        assert "last active administrator" in lockout.json()["error"]["message"].lower()

        deact_lockout = await client.post(
            f"/api/v1/admin/customers/{sole_admin.id}/deactivate",
            json={"reason": "Accidental self-deactivation"},
        )
        assert deact_lockout.status_code == 409
        assert len(repo.history) == 2
