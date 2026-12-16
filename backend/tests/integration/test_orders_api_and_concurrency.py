"""PostgreSQL integration and concurrency tests for Orders & Checkout.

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
from sqlalchemy import delete, select, update

from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager
from app.core.redis import RedisManager
from app.main import create_app
from app.modules.auth.router import get_auth_redis_manager
from app.modules.auth.security import hash_password
from app.modules.cart.models import Cart
from app.modules.inventory.models import (
    Inventory,
    InventoryReservation,
    InventoryTransaction,
    ReservationStatus,
)
from app.modules.orders.models import Order, OrderStatus, PaymentStatus
from app.modules.orders.service import OrderService
from app.modules.products.models import Product, ProductStatus
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


def _shipping_payload() -> dict[str, object]:
    return {
        "full_name": "Priya Nair",
        "phone_number": "+14155550123",
        "line1": "742 Evergreen Terrace",
        "city": "San Jose",
        "state": "CA",
        "postal_code": "95112",
        "country": "US",
    }


@pytest_asyncio.fixture
async def orders_integration_env() -> AsyncIterator[
    tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
        uuid.UUID,
    ]
]:
    """Provide HTTPX client, DB manager, admin/customer headers, and two stocked products."""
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
    product_a_id = uuid.uuid4()
    product_b_id = uuid.uuid4()

    async with db_mgr.session() as seed_session:
        seed_session.add_all(
            [
                Product(
                    id=product_a_id,
                    name=f"Order Product A {suffix}",
                    slug=f"ord-prod-a-{suffix}",
                    sku=f"ORD-SKU-A-{suffix}",
                    base_price=Decimal("40.00"),
                    currency="USD",
                    status=ProductStatus.ACTIVE,
                    is_active=True,
                ),
                Product(
                    id=product_b_id,
                    name=f"Order Product B {suffix}",
                    slug=f"ord-prod-b-{suffix}",
                    sku=f"ORD-SKU-B-{suffix}",
                    base_price=Decimal("25.00"),
                    currency="USD",
                    status=ProductStatus.ACTIVE,
                    is_active=True,
                ),
            ]
        )
        await seed_session.commit()

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"ord-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        created_emails.append(email)
        password = "Order!Pass#2026"
        async with db_mgr.session() as session:
            repo = UserRepository(session)
            role = await repo.get_role_by_name(role_name)
            assert role is not None
            user = User(
                email=email,
                password_hash=hash_password(password),
                first_name=role_name.title(),
                last_name="Tester",
                is_active=True,
                is_verified=True,
            )
            session.add(user)
            await session.flush()
            await repo.assign_role(user.id, role.id)
            await session.commit()

        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        token = login_resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            admin_headers = await _create_and_login(client, RoleName.ADMIN)
            customer1_headers = await _create_and_login(client, RoleName.CUSTOMER)
            customer2_headers = await _create_and_login(client, RoleName.CUSTOMER)
            yield (
                client,
                db_mgr,
                admin_headers,
                customer1_headers,
                customer2_headers,
                product_a_id,
                product_b_id,
            )
    finally:
        async with db_mgr.session() as cleanup:
            user_ids = list(
                (
                    await cleanup.execute(
                        select(User.id).where(User.email.in_(created_emails))
                    )
                )
                .scalars()
                .all()
            )
            if user_ids:
                order_ids = list(
                    (
                        await cleanup.execute(
                            select(Order.id).where(Order.user_id.in_(user_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if order_ids:
                    await cleanup.execute(
                        delete(InventoryReservation).where(
                            InventoryReservation.order_id.in_(order_ids)
                        )
                    )
                await cleanup.execute(delete(Order).where(Order.user_id.in_(user_ids)))
                await cleanup.execute(delete(Cart).where(Cart.user_id.in_(user_ids)))
            inv_ids = list(
                (
                    await cleanup.execute(
                        select(Inventory.id).where(
                            Inventory.product_id.in_([product_a_id, product_b_id])
                        )
                    )
                )
                .scalars()
                .all()
            )
            if inv_ids:
                await cleanup.execute(
                    delete(InventoryReservation).where(
                        InventoryReservation.inventory_id.in_(inv_ids)
                    )
                )
                await cleanup.execute(
                    delete(InventoryTransaction).where(
                        InventoryTransaction.inventory_id.in_(inv_ids)
                    )
                )
                await cleanup.execute(delete(Inventory).where(Inventory.id.in_(inv_ids)))
            await cleanup.execute(
                delete(Product).where(Product.id.in_([product_a_id, product_b_id]))
            )
            if created_emails:
                await cleanup.execute(delete(User).where(User.email.in_(created_emails)))
            await cleanup.commit()

        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_checkout_snapshots_idempotency_and_rbac(
    orders_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
        uuid.UUID,
    ],
) -> None:
    """Verify atomic checkout, historical snapshots, idempotency, and RBAC boundaries."""
    (
        client,
        db_mgr,
        admin_headers,
        customer1_headers,
        customer2_headers,
        product_a_id,
        _,
    ) = orders_integration_env

    inv_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_a_id),
            "warehouse_code": "WH-ORD-1",
            "on_hand_quantity": 5,
            "reorder_level": 1,
        },
    )
    assert inv_resp.status_code == 201
    inv_id = uuid.UUID(inv_resp.json()["id"])

    add_resp = await client.post(
        "/api/v1/cart/items",
        headers=customer1_headers,
        json={"product_id": str(product_a_id), "quantity": 2},
    )
    assert add_resp.status_code == 200

    idem_key = f"idem-{uuid.uuid4().hex[:12]}"
    checkout_body = {
        "shipping_address": _shipping_payload(),
        "shipping_method": "standard",
        "customer_notes": "Ring doorbell",
        "idempotency_key": idem_key,
    }
    co_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer1_headers,
        json=checkout_body,
    )
    assert co_resp.status_code == 201
    order_data = co_resp.json()
    order_id = order_data["id"]
    assert order_data["status"] == "pending"
    assert Decimal(order_data["subtotal"]) == Decimal("80.00")
    assert Decimal(order_data["tax_amount"]) == Decimal("6.40")
    assert Decimal(order_data["shipping_amount"]) == Decimal("9.99")
    assert Decimal(order_data["total_amount"]) == Decimal("96.39")
    assert len(order_data["items"]) == 1
    orig_name = order_data["items"][0]["product_name_snapshot"]

    async with db_mgr.session() as session:
        inv_row = await session.get(Inventory, inv_id)
        assert inv_row is not None
        assert inv_row.reserved_quantity == 2
        res_rows = (
            await session.execute(
                select(InventoryReservation).where(
                    InventoryReservation.order_id == uuid.UUID(order_id)
                )
            )
        ).scalars().all()
        assert len(res_rows) == 1
        assert res_rows[0].status == ReservationStatus.ACTIVE

        await session.execute(
            update(Product)
            .where(Product.id == product_a_id)
            .values(name="Mutated Catalog Name", base_price=Decimal("999.00"))
        )
        await session.commit()

    replay_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer1_headers,
        json=checkout_body,
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["id"] == order_id

    mismatch_body = dict(checkout_body)
    mismatch_body["shipping_method"] = "express"
    mismatch_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer1_headers,
        json=mismatch_body,
    )
    assert mismatch_resp.status_code == 409

    fetched_resp = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert fetched_resp.status_code == 200
    assert fetched_resp.json()["items"][0]["product_name_snapshot"] == orig_name
    assert Decimal(fetched_resp.json()["items"][0]["unit_price"]) == Decimal("40.00")

    other_resp = await client.get(f"/api/v1/orders/{order_id}", headers=customer2_headers)
    assert other_resp.status_code == 404

    forbidden_admin = await client.get("/api/v1/admin/orders", headers=customer1_headers)
    assert forbidden_admin.status_code == 403


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multi_item_checkout_rollback_on_insufficient_stock(
    orders_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
        uuid.UUID,
    ],
) -> None:
    """If one item fails stock allocation during checkout, the entire checkout rolls back."""
    (
        client,
        db_mgr,
        admin_headers,
        customer1_headers,
        _,
        product_a_id,
        product_b_id,
    ) = orders_integration_env

    inv_a = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_a_id),
            "warehouse_code": "WH-RB-1",
            "on_hand_quantity": 5,
            "reorder_level": 1,
        },
    )
    assert inv_a.status_code == 201
    inv_a_id = uuid.UUID(inv_a.json()["id"])

    inv_b = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_b_id),
            "warehouse_code": "WH-RB-1",
            "on_hand_quantity": 2,
            "reorder_level": 1,
        },
    )
    assert inv_b.status_code == 201

    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer1_headers,
            json={"product_id": str(product_a_id), "quantity": 2},
        )
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer1_headers,
            json={"product_id": str(product_b_id), "quantity": 2},
        )
    ).status_code == 200

    async with db_mgr.session() as session:
        inv_b_row = (
            await session.execute(
                select(Inventory).where(Inventory.product_id == product_b_id)
            )
        ).scalar_one()
        inv_b_row.on_hand_quantity = 1
        await session.commit()

    co_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer1_headers,
        json={
            "shipping_address": _shipping_payload(),
            "shipping_method": "standard",
            "idempotency_key": f"rollback-{uuid.uuid4().hex[:10]}",
        },
    )
    assert co_resp.status_code == 409

    async with db_mgr.session() as session:
        inv_a_row = await session.get(Inventory, inv_a_id)
        assert inv_a_row is not None
        assert inv_a_row.reserved_quantity == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_checkouts_prevent_overselling(
    orders_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
        uuid.UUID,
    ],
) -> None:
    """Two customers racing for the last unit result in one 201 and one 409."""
    (
        client,
        db_mgr,
        admin_headers,
        customer1_headers,
        customer2_headers,
        product_a_id,
        _,
    ) = orders_integration_env

    inv_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_a_id),
            "warehouse_code": "WH-RACE-1",
            "on_hand_quantity": 1,
            "reorder_level": 0,
        },
    )
    assert inv_resp.status_code == 201
    inv_id = uuid.UUID(inv_resp.json()["id"])

    for hdrs in (customer1_headers, customer2_headers):
        r = await client.post(
            "/api/v1/cart/items",
            headers=hdrs,
            json={"product_id": str(product_a_id), "quantity": 1},
        )
        assert r.status_code == 200

    r1, r2 = await asyncio.gather(
        client.post(
            "/api/v1/orders/checkout",
            headers=customer1_headers,
            json={
                "shipping_address": _shipping_payload(),
                "idempotency_key": f"race-1-{uuid.uuid4().hex[:8]}",
            },
        ),
        client.post(
            "/api/v1/orders/checkout",
            headers=customer2_headers,
            json={
                "shipping_address": _shipping_payload(),
                "idempotency_key": f"race-2-{uuid.uuid4().hex[:8]}",
            },
        ),
    )

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409]

    async with db_mgr.session() as session:
        inv_row = await session.get(Inventory, inv_id)
        assert inv_row is not None
        assert inv_row.reserved_quantity == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_order_lifecycle_cancellation_and_pending_expiration(
    orders_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
        uuid.UUID,
    ],
) -> None:
    """Verify admin transitions, cancellation releasing stock + refund_required, and expiry."""
    (
        client,
        db_mgr,
        admin_headers,
        customer1_headers,
        customer2_headers,
        product_a_id,
        _,
    ) = orders_integration_env

    inv_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_a_id),
            "warehouse_code": "WH-LIFE-1",
            "on_hand_quantity": 4,
            "reorder_level": 1,
        },
    )
    assert inv_resp.status_code == 201
    inv_id = uuid.UUID(inv_resp.json()["id"])

    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer1_headers,
            json={"product_id": str(product_a_id), "quantity": 1},
        )
    ).status_code == 200
    co1 = await client.post(
        "/api/v1/orders/checkout",
        headers=customer1_headers,
        json={
            "shipping_address": _shipping_payload(),
            "idempotency_key": f"life-1-{uuid.uuid4().hex[:8]}",
        },
    )
    assert co1.status_code == 201
    order1_id = co1.json()["id"]

    step1 = await client.patch(
        f"/api/v1/admin/orders/{order1_id}/status",
        headers=admin_headers,
        json={"status": "confirmed", "payment_status": "paid", "reason": "Payment captured"},
    )
    assert step1.status_code == 200
    assert step1.json()["confirmed_at"] is not None

    step2 = await client.patch(
        f"/api/v1/admin/orders/{order1_id}/status",
        headers=admin_headers,
        json={"status": "processing", "reason": "Picking items"},
    )
    assert step2.status_code == 200

    cust_cancel = await client.post(
        f"/api/v1/orders/{order1_id}/cancel",
        headers=customer1_headers,
        json={"reason": "Too late"},
    )
    assert cust_cancel.status_code == 409

    admin_cancel = await client.patch(
        f"/api/v1/admin/orders/{order1_id}/status",
        headers=admin_headers,
        json={"status": "cancelled", "reason": "Customer requested support cancel"},
    )
    assert admin_cancel.status_code == 200
    cancelled_data = admin_cancel.json()
    assert cancelled_data["status"] == "cancelled"
    assert cancelled_data["refund_required"] is True
    assert cancelled_data["payment_status"] == PaymentStatus.PAID
    assert len(cancelled_data["status_history"]) == 4

    summary_resp = await client.get("/api/v1/admin/orders/summary", headers=admin_headers)
    assert summary_resp.status_code == 200
    assert summary_resp.json()["refund_required_orders"] >= 1

    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer2_headers,
            json={"product_id": str(product_a_id), "quantity": 1},
        )
    ).status_code == 200
    co2 = await client.post(
        "/api/v1/orders/checkout",
        headers=customer2_headers,
        json={
            "shipping_address": _shipping_payload(),
            "idempotency_key": f"exp-2-{uuid.uuid4().hex[:8]}",
        },
    )
    assert co2.status_code == 201
    order2_id = uuid.UUID(co2.json()["id"])

    async with db_mgr.session() as session:
        await session.execute(
            update(Order)
            .where(Order.id == order2_id)
            .values(created_at=datetime.now(UTC) - timedelta(hours=48))
        )
        await session.commit()

    async with db_mgr.session() as session:
        expired = await OrderService(session).expire_pending_orders(older_than_hours=24)
        assert expired >= 1

    async with db_mgr.session() as session:
        order2_row = await session.get(Order, order2_id)
        assert order2_row is not None
        assert order2_row.status == OrderStatus.CANCELLED
        inv_row = await session.get(Inventory, inv_id)
        assert inv_row is not None
        assert inv_row.reserved_quantity == 0
