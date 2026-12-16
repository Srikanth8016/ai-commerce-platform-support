"""PostgreSQL integration tests for Returns, Inspection, Restocking, and Refunds.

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
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.models import PaymentStatus as OrderPaymentStatus
from app.modules.payments.models import Payment, PaymentTransaction, WebhookEvent
from app.modules.payments.providers.sandbox import SandboxPaymentProvider, sign_sandbox_webhook
from app.modules.payments.router import get_configured_payment_provider
from app.modules.products.models import Product, ProductStatus
from app.modules.refunds.models import Refund, RefundStatus, RefundTransaction
from app.modules.returns.models import ReturnItem, ReturnRequest, ReturnStatusHistory
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

_TEST_WEBHOOK_SECRET = "integration-returns-refunds-secret"


@pytest_asyncio.fixture
async def returns_integration_env() -> AsyncIterator[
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
        PAYMENT_PROVIDER="sandbox",
        PAYMENT_ENVIRONMENT="sandbox",
        PAYMENT_WEBHOOK_SECRET=_TEST_WEBHOOK_SECRET,
    )

    db_mgr = DatabaseManager()
    db_mgr.init(settings)
    no_redis_mgr = RedisManager()
    sandbox_provider = SandboxPaymentProvider(webhook_secret=_TEST_WEBHOOK_SECRET)

    app = create_app(settings=settings)
    app.dependency_overrides[get_auth_redis_manager] = lambda: no_redis_mgr
    app.dependency_overrides[get_configured_payment_provider] = lambda: sandbox_provider

    from app.core import database as db_module
    from app.modules.payments import providers as providers_pkg
    from app.modules.payments import router as payments_router_mod

    original_engine = db_module.db_manager._engine
    original_factory = db_module.db_manager._session_factory
    db_module.db_manager._engine = db_mgr._engine
    db_module.db_manager._session_factory = db_mgr._session_factory

    original_get_provider = payments_router_mod.get_payment_provider
    payments_router_mod.get_payment_provider = lambda provider_name=None: sandbox_provider
    providers_pkg.get_payment_provider = lambda provider_name=None: sandbox_provider

    created_emails: list[str] = []
    suffix = uuid.uuid4().hex[:8]
    product_id = uuid.uuid4()

    async with db_mgr.session() as seed_session:
        seed_session.add(
            Product(
                id=product_id,
                name=f"Return Test Product {suffix}",
                slug=f"ret-test-prod-{suffix}",
                sku=f"RET-SKU-{suffix}",
                base_price=Decimal("50.00"),
                currency="USD",
                status=ProductStatus.ACTIVE,
                is_active=True,
            )
        )
        await seed_session.commit()

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"ret-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        created_emails.append(email)
        password = "Ret!Pass#2026"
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
        payments_router_mod.get_payment_provider = original_get_provider
        providers_pkg.get_payment_provider = original_get_provider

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
                refund_ids = list(
                    (
                        await cleanup.execute(
                            select(Refund.id).where(Refund.user_id.in_(user_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if refund_ids:
                    await cleanup.execute(
                        delete(RefundTransaction).where(
                            RefundTransaction.refund_id.in_(refund_ids)
                        )
                    )
                    await cleanup.execute(delete(Refund).where(Refund.id.in_(refund_ids)))
                return_ids = list(
                    (
                        await cleanup.execute(
                            select(ReturnRequest.id).where(ReturnRequest.user_id.in_(user_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if return_ids:
                    await cleanup.execute(
                        delete(ReturnStatusHistory).where(
                            ReturnStatusHistory.return_request_id.in_(return_ids)
                        )
                    )
                    await cleanup.execute(
                        delete(ReturnItem).where(ReturnItem.return_request_id.in_(return_ids))
                    )
                    await cleanup.execute(
                        delete(ReturnRequest).where(ReturnRequest.id.in_(return_ids))
                    )
                payment_ids = list(
                    (
                        await cleanup.execute(
                            select(Payment.id).where(Payment.user_id.in_(user_ids))
                        )
                    )
                    .scalars()
                    .all()
                )
                if payment_ids:
                    await cleanup.execute(
                        delete(PaymentTransaction).where(
                            PaymentTransaction.payment_id.in_(payment_ids)
                        )
                    )
                    await cleanup.execute(delete(Payment).where(Payment.id.in_(payment_ids)))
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
            await cleanup.execute(delete(WebhookEvent))
            if created_emails:
                await cleanup.execute(delete(User).where(User.email.in_(created_emails)))
            await cleanup.commit()

        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


async def _create_paid_delivered_order(
    client: AsyncClient,
    db_mgr: DatabaseManager,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    product_id: uuid.UUID,
    quantity: int,
) -> tuple[str, str, uuid.UUID, str]:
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
    inv_id = uuid.UUID(inv_resp.json()["id"])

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
                "full_name": "Arjun Mehta",
                "phone_number": "+14155550188",
                "line1": "500 Howard St",
                "city": "San Francisco",
                "state": "CA",
                "postal_code": "94105",
                "country": "US",
            },
            "shipping_method": "standard",
            "idempotency_key": f"ret-ord-{uuid.uuid4().hex[:10]}",
        },
    )
    assert co_resp.status_code == 201
    order_data = co_resp.json()
    order_id = order_data["id"]
    order_item_id = order_data["items"][0]["id"]

    intent_resp = await client.post(
        "/api/v1/payments/intent",
        headers=customer_headers,
        json={"order_id": order_id, "idempotency_key": f"pay-{uuid.uuid4().hex[:10]}"},
    )
    assert intent_resp.status_code == 201
    payment_id = intent_resp.json()["id"]
    provider_payment_id = intent_resp.json()["provider_payment_id"]
    assert (
        await client.post(f"/api/v1/payments/{payment_id}/authorize", headers=customer_headers)
    ).status_code == 200
    assert (
        await client.post(f"/api/v1/payments/{payment_id}/capture", headers=customer_headers)
    ).status_code == 200

    async with db_mgr.session() as session:
        await session.execute(
            update(Order)
            .where(Order.id == uuid.UUID(order_id))
            .values(status=OrderStatus.DELIVERED)
        )
        await session.commit()

    return order_id, order_item_id, inv_id, provider_payment_id


@pytest.mark.integration
@pytest.mark.asyncio
async def test_return_inspection_restocking_and_partial_refund_lifecycle(
    returns_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Verify return request -> approve -> receive -> inspect/restock -> refund & RBAC."""
    (
        client,
        db_mgr,
        admin_headers,
        support_headers,
        customer1_headers,
        customer2_headers,
        product_id,
    ) = returns_integration_env

    order_id, order_item_id, inv_id, _ = await _create_paid_delivered_order(
        client, db_mgr, admin_headers, customer1_headers, product_id, quantity=3
    )

    ret_resp = await client.post(
        "/api/v1/returns",
        headers=customer1_headers,
        json={
            "order_id": order_id,
            "return_reason": "damaged",
            "customer_description": "2 ok, 1 box crushed",
            "items": [{"order_item_id": order_item_id, "quantity": 3}],
        },
    )
    assert ret_resp.status_code == 201
    return_id = ret_resp.json()["id"]

    dup_ret = await client.post(
        "/api/v1/returns",
        headers=customer1_headers,
        json={
            "order_id": order_id,
            "return_reason": "damaged",
            "items": [{"order_item_id": order_item_id, "quantity": 1}],
        },
    )
    assert dup_ret.status_code == 409

    assert (
        await client.post(
            f"/api/v1/admin/returns/{return_id}/approve",
            headers=admin_headers,
            json={
                "return_carrier_code": "sandbox",
                "return_tracking_number": "SIM-RET-TRK-001",
            },
        )
    ).status_code == 200

    assert (
        await client.post(
            f"/api/v1/admin/returns/{return_id}/receive",
            headers=admin_headers,
        )
    ).status_code == 200

    # Inspect: 2 sellable + 1 damaged -> only 2 units should restock
    insp_resp = await client.post(
        f"/api/v1/admin/returns/{return_id}/inspect",
        headers=admin_headers,
        json={
            "items": [
                {
                    "order_item_id": order_item_id,
                    "quantity_accepted": 2,
                    "quantity_rejected": 1,
                    "condition": "sellable",
                    "inspection_notes": "2 unopened sellable, 1 crushed",
                }
            ]
        },
    )
    assert insp_resp.status_code == 200
    assert insp_resp.json()["status"] == "approved_for_refund"
    assert insp_resp.json()["items"][0]["quantity_restocked"] == 2

    async with db_mgr.session() as session:
        inv_row = await session.get(Inventory, inv_id)
        assert inv_row is not None
        assert inv_row.on_hand_quantity == 12

    idem_key = f"rfd-{uuid.uuid4().hex[:10]}"
    rfd_resp = await client.post(
        f"/api/v1/admin/returns/{return_id}/refund",
        headers=admin_headers,
        json={"idempotency_key": idem_key, "reason": "Partial return refund"},
    )
    assert rfd_resp.status_code == 201
    refund_data = rfd_resp.json()
    refund_id = refund_data["id"]
    assert refund_data["status"] == RefundStatus.SUCCEEDED
    assert Decimal(refund_data["amount"]) == Decimal("108.00")

    # Idempotent replay returns 200 OK
    rfd_replay = await client.post(
        f"/api/v1/admin/returns/{return_id}/refund",
        headers=admin_headers,
        json={"idempotency_key": idem_key, "reason": "Partial return refund"},
    )
    assert rfd_replay.status_code == 200
    assert rfd_replay.json()["id"] == refund_id

    # Duplicate refund attempt with new key fails
    rfd_dup = await client.post(
        f"/api/v1/admin/returns/{return_id}/refund",
        headers=admin_headers,
        json={"idempotency_key": f"rfd-new-{uuid.uuid4().hex[:8]}"},
    )
    assert rfd_dup.status_code == 409

    ord_after = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert ord_after.json()["payment_status"] == OrderPaymentStatus.PARTIALLY_REFUNDED
    assert ord_after.json()["status"] == OrderStatus.DELIVERED

    # RBAC boundaries
    assert (
        await client.get(f"/api/v1/returns/{return_id}", headers=customer2_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/refunds/{refund_id}", headers=customer1_headers)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/refunds/{refund_id}", headers=customer2_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/admin/refunds/{refund_id}", headers=support_headers)
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/returns/{return_id}/refund",
            headers=support_headers,
            json={"idempotency_key": "sup-blocked-001"},
        )
    ).status_code == 403


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_return_requests_and_refund_webhook(
    returns_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Concurrent return requests serialize cleanly; refund webhook updates processing refund."""
    (
        client,
        db_mgr,
        admin_headers,
        _,
        customer1_headers,
        _,
        product_id,
    ) = returns_integration_env

    order_id, order_item_id, _, provider_payment_id = await _create_paid_delivered_order(
        client, db_mgr, admin_headers, customer1_headers, product_id, quantity=2
    )

    req_body = {
        "order_id": order_id,
        "return_reason": "wrong_item",
        "items": [{"order_item_id": order_item_id, "quantity": 2}],
    }
    r1, r2 = await asyncio.gather(
        client.post("/api/v1/returns", headers=customer1_headers, json=req_body),
        client.post("/api/v1/returns", headers=customer1_headers, json=req_body),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]

    # Verify refund webhook signature & processing
    async with db_mgr.session() as session:
        pay_row = (
            await session.execute(
                select(Payment).where(Payment.provider_payment_id == provider_payment_id)
            )
        ).scalar_one()
        rfd = Refund(
            refund_number=f"RFD-WH-{uuid.uuid4().hex[:6]}",
            order_id=uuid.UUID(order_id),
            payment_id=pay_row.id,
            user_id=pay_row.user_id,
            provider="sandbox",
            provider_refund_id=f"sbx_ref_wh_{uuid.uuid4().hex[:8]}",
            idempotency_key=f"wh-rfd-{uuid.uuid4().hex[:8]}",
            request_fingerprint="fp",
            amount=pay_row.amount,
            currency="USD",
            status=RefundStatus.PROCESSING,
            reason="Webhook refund test",
        )
        session.add(rfd)
        await session.commit()
        provider_refund_id = rfd.provider_refund_id
        refund_id = rfd.id

    wh_body = json.dumps(
        {
            "event_id": f"evt_rfd_{uuid.uuid4().hex[:8]}",
            "event_type": "refund.succeeded",
            "provider_payment_id": provider_payment_id,
            "provider_refund_id": provider_refund_id,
            "provider_transaction_id": f"tx_rfd_{uuid.uuid4().hex[:8]}",
        }
    ).encode("utf-8")
    wh_sig = sign_sandbox_webhook(wh_body, _TEST_WEBHOOK_SECRET)

    wh_resp = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=wh_body,
        headers={"X-Sandbox-Signature": wh_sig},
    )
    assert wh_resp.status_code == 200
    assert wh_resp.json()["processing_status"] == "processed"

    async with db_mgr.session() as session:
        updated_rfd = await session.get(Refund, refund_id)
        assert updated_rfd is not None
        assert updated_rfd.status == RefundStatus.SUCCEEDED
