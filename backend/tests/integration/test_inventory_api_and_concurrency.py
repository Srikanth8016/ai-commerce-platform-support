"""PostgreSQL integration and concurrency tests for Inventory management.

Run against live PostgreSQL with Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager
from app.core.exceptions import ConflictError
from app.core.redis import RedisManager
from app.main import create_app
from app.modules.auth.router import get_auth_redis_manager
from app.modules.auth.security import hash_password
from app.modules.inventory.models import Inventory, ReservationStatus
from app.modules.inventory.schemas import StockReservationRequest
from app.modules.inventory.services import InventoryService
from app.modules.products.models import Product, ProductStatus
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest_asyncio.fixture
async def inventory_integration_env() -> AsyncIterator[
    tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ]
]:
    """Provide HTTPX client, DB manager, admin/customer headers, and a test product."""
    base_settings = get_settings()
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        APP_ENV="testing",
        APP_DEBUG=True,
        SECRET_KEY="integration-test-jwt-secret-key-not-for-prod",
        DATABASE_URL=base_settings.DATABASE_URL.get_secret_value(),
        REDIS_URL=base_settings.REDIS_URL.get_secret_value(),
        CELERY_BROKER_URL=base_settings.CELERY_BROKER_URL.get_secret_value(),
        CELERY_RESULT_BACKEND=base_settings.CELERY_RESULT_BACKEND.get_secret_value(),
        AUTH_LOGIN_RATE_LIMIT_ATTEMPTS=100,
    )

    db_mgr = DatabaseManager()
    db_mgr.init(settings)
    no_redis_mgr = RedisManager()

    app = create_app(settings=settings)
    app.dependency_overrides[get_auth_redis_manager] = lambda: no_redis_mgr

    from app.core import database as db_module

    original_engine = db_module.db_manager._engine
    original_factory = db_module.db_manager._session_factory
    db_module.db_manager._engine = db_mgr._engine
    db_module.db_manager._session_factory = db_mgr._session_factory

    created_emails: list[str] = []
    suffix = uuid.uuid4().hex[:8]
    product_id = uuid.uuid4()

    async with db_mgr.session() as seed_session:
        seed_session.add(
            Product(
                id=product_id,
                name=f"Inventory Test Product {suffix}",
                slug=f"inv-test-product-{suffix}",
                sku=f"INV-SKU-{suffix}",
                base_price=Decimal("49.99"),
                currency="USD",
                status=ProductStatus.ACTIVE,
                is_active=True,
            )
        )

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"inv-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        password = "Inv!User#2026"
        created_emails.append(email)
        async with db_mgr.session() as session:
            repo = UserRepository(session)
            role = await repo.get_role_by_name(role_name)
            assert role is not None
            user = await repo.create_user(
                email=email,
                password_hash=hash_password(password),
                first_name=role_name.title(),
                last_name="Inventory",
                is_active=True,
                is_verified=True,
            )
            await repo.assign_role(user.id, role.id)

        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert resp.status_code == 200
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            admin_headers = await _create_and_login(client, RoleName.ADMIN)
            customer_headers = await _create_and_login(client, RoleName.CUSTOMER)
            yield client, db_mgr, admin_headers, customer_headers, product_id
    finally:
        async with db_mgr.session() as cleanup_session:
            await cleanup_session.execute(delete(Product).where(Product.id == product_id))
            if created_emails:
                await cleanup_session.execute(
                    delete(User).where(User.email.in_(created_emails))
                )
        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_inventory_end_to_end_lifecycle_and_rbac(
    inventory_integration_env: tuple[
        AsyncClient, DatabaseManager, dict[str, str], dict[str, str], uuid.UUID
    ],
) -> None:
    """Verify inventory CRUD, stock ops, low-stock, history, and RBAC."""
    client, _db_mgr, admin_headers, customer_headers, product_id = inventory_integration_env

    # Customer cannot access internal inventory endpoints.
    assert (await client.get("/api/v1/inventory", headers=customer_headers)).status_code == 403
    assert (
        await client.post(
            "/api/v1/inventory",
            headers=customer_headers,
            json={"product_id": str(product_id), "on_hand_quantity": 10},
        )
    ).status_code == 403

    # Admin creates inventory record; duplicate is rejected with 409.
    create_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_id),
            "warehouse_code": "WH-EAST",
            "on_hand_quantity": 10,
            "reorder_level": 8,
        },
    )
    assert create_resp.status_code == 201
    inv_id = create_resp.json()["id"]
    assert create_resp.json()["available_quantity"] == 10

    dup_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={"product_id": str(product_id), "warehouse_code": "WH-EAST"},
    )
    assert dup_resp.status_code == 409

    # Receive (+5 => 15) and Adjust (-2 => 13).
    recv_resp = await client.post(
        f"/api/v1/inventory/{inv_id}/receive",
        headers=admin_headers,
        json={"quantity": 5, "idempotency_key": f"recv-{inv_id}"},
    )
    assert recv_resp.status_code == 200
    assert recv_resp.json()["on_hand_quantity"] == 15

    adj_resp = await client.post(
        f"/api/v1/inventory/{inv_id}/adjust",
        headers=admin_headers,
        json={"adjustment": -2, "reason": "Cycle count variance"},
    )
    assert adj_resp.status_code == 200
    assert adj_resp.json()["on_hand_quantity"] == 13

    # Reserve 6 => available becomes 7 (<= reorder_level 8 -> low-stock).
    res_resp = await client.post(
        f"/api/v1/inventory/{inv_id}/reserve",
        headers=admin_headers,
        json={"quantity": 6, "reservation_reference": f"ord-{inv_id}"},
    )
    assert res_resp.status_code == 201
    res_id = res_resp.json()["id"]

    low_resp = await client.get(
        "/api/v1/inventory/low-stock",
        headers=admin_headers,
        params={"warehouse_code": "WH-EAST"},
    )
    assert low_resp.status_code == 200
    assert any(item["id"] == inv_id for item in low_resp.json()["items"])

    # Confirm reservation => on_hand 7, reserved 0, available 7.
    conf_resp = await client.post(
        f"/api/v1/inventory/reservations/{res_id}/confirm",
        headers=admin_headers,
        json={},
    )
    assert conf_resp.status_code == 200
    assert conf_resp.json()["status"] == "confirmed"

    # Duplicate confirmation rejected.
    dup_conf = await client.post(
        f"/api/v1/inventory/reservations/{res_id}/confirm",
        headers=admin_headers,
        json={},
    )
    assert dup_conf.status_code == 409

    # Transaction history reflects all operations.
    tx_resp = await client.get(
        f"/api/v1/inventory/{inv_id}/transactions",
        headers=admin_headers,
    )
    assert tx_resp.status_code == 200
    assert tx_resp.json()["total"] == 5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_reservations_prevent_overselling_and_expiration(
    inventory_integration_env: tuple[
        AsyncClient, DatabaseManager, dict[str, str], dict[str, str], uuid.UUID
    ],
) -> None:
    """Prove PostgreSQL SELECT FOR UPDATE prevents overselling when available=1."""
    client, db_mgr, admin_headers, _cust_headers, product_id = inventory_integration_env

    create_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_id),
            "warehouse_code": "WH-CONC",
            "on_hand_quantity": 1,
            "reorder_level": 1,
        },
    )
    assert create_resp.status_code == 201
    inv_id = uuid.UUID(create_resp.json()["id"])

    async def _attempt_reserve(ref: str) -> str:
        try:
            async with db_mgr.session() as session:
                svc = InventoryService(session)
                await svc.reserve_stock(
                    inv_id,
                    StockReservationRequest(quantity=1, reservation_reference=ref),
                )
            return "ok"
        except ConflictError:
            return "conflict"

    results = await asyncio.gather(
        _attempt_reserve("concurrent-buyer-1"),
        _attempt_reserve("concurrent-buyer-2"),
    )
    assert sorted(results) == ["conflict", "ok"]

    # Verify DB state never exceeded on_hand_quantity.
    async with db_mgr.session() as session:
        row = (
            await session.execute(select(Inventory).where(Inventory.id == inv_id))
        ).scalar_one()
        assert row.on_hand_quantity == 1
        assert row.reserved_quantity == 1
        assert row.available_quantity == 0

    # Force reservation expiration and verify idempotent expiration batch.
    async with db_mgr.session() as session:
        svc = InventoryService(session)
        res_list = await svc.list_reservations(inventory_id=inv_id, status=ReservationStatus.ACTIVE)
        assert res_list.total == 1
        # Backdate expires_at directly to simulate TTL expiration.
        from sqlalchemy import update

        from app.modules.inventory.models import InventoryReservation

        await session.execute(
            update(InventoryReservation)
            .where(InventoryReservation.id == res_list.items[0].id)
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=5))
        )

    async with db_mgr.session() as session:
        svc = InventoryService(session)
        assert await svc.expire_reservations(batch_size=50) == 1
        assert await svc.expire_reservations(batch_size=50) == 0

    async with db_mgr.session() as session:
        row = (
            await session.execute(select(Inventory).where(Inventory.id == inv_id))
        ).scalar_one()
        assert row.reserved_quantity == 0
        assert row.available_quantity == 1
