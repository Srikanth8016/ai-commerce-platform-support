"""PostgreSQL integration and concurrency tests for Shipping & Delivery.

Run against live PostgreSQL with Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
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
)
from app.modules.orders.models import (
    FulfillmentStatus,
    Order,
    OrderStatus,
)
from app.modules.orders.models import (
    PaymentStatus as OrderPaymentStatus,
)
from app.modules.products.models import Product, ProductStatus
from app.modules.shipping.models import (
    Shipment,
    ShipmentItem,
    ShipmentTrackingEvent,
    ShippingWebhookEvent,
)
from app.modules.shipping.providers.sandbox import (
    SandboxShippingProvider,
    sign_shipping_webhook,
)
from app.modules.shipping.router import get_configured_shipping_provider
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

_TEST_SHIPPING_SECRET = "integration-sandbox-shipping-secret"


@pytest_asyncio.fixture
async def shipping_integration_env() -> AsyncIterator[
    tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ]
]:
    """Provide HTTPX client, DB manager, role headers, and a stocked product."""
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
        SHIPPING_PROVIDER="sandbox",
        SHIPPING_ENVIRONMENT="sandbox",
        SHIPPING_WEBHOOK_SECRET=_TEST_SHIPPING_SECRET,
    )

    db_mgr = DatabaseManager()
    db_mgr.init(settings)
    no_redis_mgr = RedisManager()
    sandbox_provider = SandboxShippingProvider(webhook_secret=_TEST_SHIPPING_SECRET)

    app = create_app(settings=settings)
    app.dependency_overrides[get_auth_redis_manager] = lambda: no_redis_mgr
    app.dependency_overrides[get_configured_shipping_provider] = lambda: sandbox_provider

    from app.core import database as db_module
    from app.modules.shipping import providers as ship_providers_pkg
    from app.modules.shipping import router as ship_router_mod

    original_engine = db_module.db_manager._engine
    original_factory = db_module.db_manager._session_factory
    db_module.db_manager._engine = db_mgr._engine
    db_module.db_manager._session_factory = db_mgr._session_factory

    original_get_provider = ship_router_mod.get_shipping_provider
    ship_router_mod.get_shipping_provider = lambda provider_name=None: sandbox_provider
    ship_providers_pkg.get_shipping_provider = lambda provider_name=None: sandbox_provider

    created_emails: list[str] = []
    suffix = uuid.uuid4().hex[:8]
    product_id = uuid.uuid4()

    async with db_mgr.session() as seed_session:
        seed_session.add(
            Product(
                id=product_id,
                name=f"Shipping Test Product {suffix}",
                slug=f"shp-test-prod-{suffix}",
                sku=f"SHP-SKU-{suffix}",
                base_price=Decimal("30.00"),
                currency="USD",
                status=ProductStatus.ACTIVE,
                is_active=True,
            )
        )
        await seed_session.commit()

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"shp-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        created_emails.append(email)
        password = "Ship!Pass#2026"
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
        return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            admin_headers = await _create_and_login(client, RoleName.ADMIN)
            support_headers = await _create_and_login(client, RoleName.SUPPORT_AGENT)
            customer1_headers = await _create_and_login(client, RoleName.CUSTOMER)
            customer2_headers = await _create_and_login(client, RoleName.CUSTOMER)
            yield (
                client,
                db_mgr,
                admin_headers,
                support_headers,
                customer1_headers,
                customer2_headers,
                product_id,
            )
    finally:
        ship_router_mod.get_shipping_provider = original_get_provider
        ship_providers_pkg.get_shipping_provider = original_get_provider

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
                    shipment_ids = list(
                        (
                            await cleanup.execute(
                                select(Shipment.id).where(Shipment.order_id.in_(order_ids))
                            )
                        )
                        .scalars()
                        .all()
                    )
                    if shipment_ids:
                        await cleanup.execute(
                            delete(ShipmentTrackingEvent).where(
                                ShipmentTrackingEvent.shipment_id.in_(shipment_ids)
                            )
                        )
                        await cleanup.execute(
                            delete(ShipmentItem).where(
                                ShipmentItem.shipment_id.in_(shipment_ids)
                            )
                        )
                        await cleanup.execute(
                            delete(Shipment).where(Shipment.id.in_(shipment_ids))
                        )
                    await cleanup.execute(
                        delete(InventoryReservation).where(
                            InventoryReservation.order_id.in_(order_ids)
                        )
                    )
                    await cleanup.execute(delete(Order).where(Order.id.in_(order_ids)))
                await cleanup.execute(delete(Cart).where(Cart.user_id.in_(user_ids)))
            inv_ids = list(
                (
                    await cleanup.execute(
                        select(Inventory.id).where(Inventory.product_id == product_id)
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
            await cleanup.execute(delete(Product).where(Product.id == product_id))
            await cleanup.execute(delete(ShippingWebhookEvent))
            if created_emails:
                await cleanup.execute(delete(User).where(User.email.in_(created_emails)))
            await cleanup.commit()

        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


async def _create_paid_order(
    client: AsyncClient,
    db_mgr: DatabaseManager,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    product_id: uuid.UUID,
    quantity: int,
) -> tuple[str, str]:
    inv_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_id),
            "warehouse_code": f"WH-{uuid.uuid4().hex[:6].upper()}",
            "on_hand_quantity": 10,
            "reorder_level": 1,
        },
    )
    assert inv_resp.status_code == 201

    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer_headers,
            json={"product_id": str(product_id), "quantity": quantity},
        )
    ).status_code == 200

    co_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer_headers,
        json={
            "shipping_address": {
                "full_name": "Meera Iyer",
                "phone_number": "+14155550144",
                "line1": "200 Pine St",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
                "country": "US",
            },
            "shipping_method": "standard",
            "idempotency_key": f"shp-ord-{uuid.uuid4().hex[:10]}",
        },
    )
    assert co_resp.status_code == 201
    order_data = co_resp.json()
    order_id = order_data["id"]
    order_item_id = order_data["items"][0]["id"]

    async with db_mgr.session() as session:
        await session.execute(
            update(Order)
            .where(Order.id == uuid.UUID(order_id))
            .values(status=OrderStatus.CONFIRMED, payment_status=OrderPaymentStatus.PAID)
        )
        await session.commit()

    return order_id, order_item_id


@pytest.mark.integration
@pytest.mark.asyncio
async def test_partial_shipments_tracking_webhooks_and_fulfillment_sync(
    shipping_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Verify partial fulfillment, carrier webhooks, delivered protection, and RBAC."""
    (
        client,
        db_mgr,
        admin_headers,
        support_headers,
        customer1_headers,
        customer2_headers,
        product_id,
    ) = shipping_integration_env

    order_id, order_item_id = await _create_paid_order(
        client, db_mgr, admin_headers, customer1_headers, product_id, quantity=3
    )

    excess = await client.post(
        "/api/v1/admin/shipments",
        headers=admin_headers,
        json={
            "order_id": order_id,
            "items": [{"order_item_id": order_item_id, "quantity": 4}],
        },
    )
    assert excess.status_code == 409

    # Shipment 1: 2 of 3 units
    shp1_resp = await client.post(
        "/api/v1/admin/shipments",
        headers=admin_headers,
        json={
            "order_id": order_id,
            "items": [{"order_item_id": order_item_id, "quantity": 2}],
        },
    )
    assert shp1_resp.status_code == 201
    shp1_id = shp1_resp.json()["id"]

    assert (
        await client.post(
            f"/api/v1/admin/shipments/{shp1_id}/pack",
            headers=admin_headers,
        )
    ).status_code == 200
    disp1 = await client.post(
        f"/api/v1/admin/shipments/{shp1_id}/dispatch",
        headers=admin_headers,
    )
    assert disp1.status_code == 200
    disp1_data = disp1.json()
    assert disp1_data["tracking_number"].startswith("SIM-TRK-")

    ord_after_1 = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert ord_after_1.status_code == 200
    assert ord_after_1.json()["fulfillment_status"] == FulfillmentStatus.PARTIALLY_FULFILLED
    assert ord_after_1.json()["status"] == OrderStatus.SHIPPED
    assert ord_after_1.json()["payment_status"] == OrderPaymentStatus.PAID

    # Shipment 2: remaining 1 unit
    shp2_resp = await client.post(
        "/api/v1/admin/shipments",
        headers=admin_headers,
        json={
            "order_id": order_id,
            "items": [{"order_item_id": order_item_id, "quantity": 1}],
        },
    )
    assert shp2_resp.status_code == 201
    shp2_id = shp2_resp.json()["id"]

    assert (
        await client.post(
            f"/api/v1/admin/shipments/{shp2_id}/pack",
            headers=admin_headers,
        )
    ).status_code == 200
    disp2 = await client.post(
        f"/api/v1/admin/shipments/{shp2_id}/dispatch",
        headers=admin_headers,
    )
    assert disp2.status_code == 200
    disp2_data = disp2.json()

    ord_after_2 = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert ord_after_2.json()["fulfillment_status"] == FulfillmentStatus.FULFILLED
    assert ord_after_2.json()["status"] == OrderStatus.SHIPPED

    # Invalid signature rejected
    bad_wh = await client.post(
        "/api/v1/shipping/webhooks/sandbox",
        content=b"{}",
        headers={"X-Shipping-Signature": "t=1,v1=bad"},
    )
    assert bad_wh.status_code == 401

    # Deliver Shipment 1 via webhook -> Order still NOT delivered yet
    wh1_body = json.dumps(
        {
            "event_id": f"evt_del1_{uuid.uuid4().hex[:8]}",
            "event_type": "shipment.delivered",
            "carrier_shipment_id": disp1_data["carrier_shipment_id"],
            "location": "Seattle, WA",
        }
    ).encode("utf-8")
    wh1_sig = sign_shipping_webhook(wh1_body, _TEST_SHIPPING_SECRET)
    assert (
        await client.post(
            "/api/v1/shipping/webhooks/sandbox",
            content=wh1_body,
            headers={"X-Shipping-Signature": wh1_sig},
        )
    ).status_code == 200

    # Duplicate webhook is idempotent
    dup_wh1 = await client.post(
        "/api/v1/shipping/webhooks/sandbox",
        content=wh1_body,
        headers={"X-Shipping-Signature": wh1_sig},
    )
    assert dup_wh1.status_code == 200
    assert dup_wh1.json()["processing_status"] == "processed"

    # Stale in_transit after delivered is ignored
    stale_body = json.dumps(
        {
            "event_id": f"evt_stale_{uuid.uuid4().hex[:8]}",
            "event_type": "shipment.in_transit",
            "carrier_shipment_id": disp1_data["carrier_shipment_id"],
        }
    ).encode("utf-8")
    stale_sig = sign_shipping_webhook(stale_body, _TEST_SHIPPING_SECRET)
    stale_resp = await client.post(
        "/api/v1/shipping/webhooks/sandbox",
        content=stale_body,
        headers={"X-Shipping-Signature": stale_sig},
    )
    assert stale_resp.status_code == 200
    assert stale_resp.json()["processing_status"] == "ignored"

    ord_mid = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert ord_mid.json()["status"] == OrderStatus.SHIPPED

    # Deliver Shipment 2 -> Now Order becomes DELIVERED
    wh2_body = json.dumps(
        {
            "event_id": f"evt_del2_{uuid.uuid4().hex[:8]}",
            "event_type": "shipment.delivered",
            "carrier_shipment_id": disp2_data["carrier_shipment_id"],
            "location": "Seattle, WA",
        }
    ).encode("utf-8")
    wh2_sig = sign_shipping_webhook(wh2_body, _TEST_SHIPPING_SECRET)
    assert (
        await client.post(
            "/api/v1/shipping/webhooks/sandbox",
            content=wh2_body,
            headers={"X-Shipping-Signature": wh2_sig},
        )
    ).status_code == 200

    ord_final = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert ord_final.json()["status"] == OrderStatus.DELIVERED
    assert ord_final.json()["payment_status"] == OrderPaymentStatus.PAID

    # RBAC checks
    cust1_view = await client.get(f"/api/v1/shipments/{shp1_id}", headers=customer1_headers)
    assert cust1_view.status_code == 200
    cust2_view = await client.get(f"/api/v1/shipments/{shp1_id}", headers=customer2_headers)
    assert cust2_view.status_code == 404
    support_read = await client.get(
        f"/api/v1/admin/shipments/{shp1_id}",
        headers=support_headers,
    )
    assert support_read.status_code == 200
    support_dispatch = await client.post(
        f"/api/v1/admin/shipments/{shp1_id}/dispatch",
        headers=support_headers,
    )
    assert support_dispatch.status_code == 403


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_shipment_allocations_prevent_over_fulfillment(
    shipping_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Two concurrent shipment creations for the same order item yield 201 and 409."""
    (
        client,
        db_mgr,
        admin_headers,
        _,
        customer1_headers,
        _,
        product_id,
    ) = shipping_integration_env

    order_id, order_item_id = await _create_paid_order(
        client, db_mgr, admin_headers, customer1_headers, product_id, quantity=2
    )

    payload = {
        "order_id": order_id,
        "items": [{"order_item_id": order_item_id, "quantity": 2}],
    }
    r1, r2 = await asyncio.gather(
        client.post("/api/v1/admin/shipments", headers=admin_headers, json=payload),
        client.post("/api/v1/admin/shipments", headers=admin_headers, json=payload),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
