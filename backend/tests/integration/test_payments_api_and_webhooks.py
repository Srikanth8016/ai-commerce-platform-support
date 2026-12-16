"""PostgreSQL integration tests for Payments, Webhooks, RBAC, and Reconciliation.

Run against live PostgreSQL with Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

import json
import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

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
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

_TEST_WEBHOOK_SECRET = "integration-sandbox-webhook-secret"


@pytest_asyncio.fixture
async def payments_integration_env() -> AsyncIterator[
    tuple[
        AsyncClient,
        DatabaseManager,
        SandboxPaymentProvider,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ]
]:
    """Provide HTTPX client, DB manager, shared sandbox provider, role headers, and product."""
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
                name=f"Payment Test Product {suffix}",
                slug=f"pay-test-prod-{suffix}",
                sku=f"PAY-SKU-{suffix}",
                base_price=Decimal("60.00"),
                currency="USD",
                status=ProductStatus.ACTIVE,
                is_active=True,
            )
        )
        await seed_session.commit()

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"pay-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        created_emails.append(email)
        password = "Pay!Pass#2026"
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
                sandbox_provider,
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
                    await cleanup.execute(
                        delete(Payment).where(Payment.id.in_(payment_ids))
                    )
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


async def _create_order_for_customer(
    client: AsyncClient,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    product_id: uuid.UUID,
) -> dict[str, object]:
    inv_resp = await client.post(
        "/api/v1/inventory",
        headers=admin_headers,
        json={
            "product_id": str(product_id),
            "warehouse_code": f"WH-{uuid.uuid4().hex[:6].upper()}",
            "on_hand_quantity": 5,
            "reorder_level": 1,
        },
    )
    assert inv_resp.status_code == 201

    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer_headers,
            json={"product_id": str(product_id), "quantity": 1},
        )
    ).status_code == 200

    co_resp = await client.post(
        "/api/v1/orders/checkout",
        headers=customer_headers,
        json={
            "shipping_address": {
                "full_name": "Kiran Patel",
                "phone_number": "+14155550177",
                "line1": "100 Main St",
                "city": "Austin",
                "state": "TX",
                "postal_code": "78701",
                "country": "US",
            },
            "shipping_method": "standard",
            "idempotency_key": f"ord-{uuid.uuid4().hex[:10]}",
        },
    )
    assert co_resp.status_code == 201
    return dict(co_resp.json())


@pytest.mark.integration
@pytest.mark.asyncio
async def test_payment_intent_authorize_capture_idempotency_and_rbac(
    payments_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        SandboxPaymentProvider,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Verify full intent -> authorize -> capture lifecycle, idempotency, and RBAC."""
    (
        client,
        _,
        _,
        admin_headers,
        support_headers,
        customer1_headers,
        customer2_headers,
        product_id,
    ) = payments_integration_env

    order = await _create_order_for_customer(
        client, admin_headers, customer1_headers, product_id
    )
    order_id = str(order["id"])
    expected_total = Decimal(str(order["total_amount"]))

    idem_key = f"pay-{uuid.uuid4().hex[:10]}"
    intent_resp = await client.post(
        "/api/v1/payments/intent",
        headers=customer1_headers,
        json={"order_id": order_id, "payment_method_type": "card", "idempotency_key": idem_key},
    )
    assert intent_resp.status_code == 201
    payment_data = intent_resp.json()
    payment_id = payment_data["id"]
    assert Decimal(payment_data["amount"]) == expected_total
    assert payment_data["status"] == "pending"

    replay_resp = await client.post(
        "/api/v1/payments/intent",
        headers=customer1_headers,
        json={"order_id": order_id, "payment_method_type": "card", "idempotency_key": idem_key},
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["id"] == payment_id

    mismatch_resp = await client.post(
        "/api/v1/payments/intent",
        headers=customer1_headers,
        json={"order_id": order_id, "payment_method_type": "upi", "idempotency_key": idem_key},
    )
    assert mismatch_resp.status_code == 409

    auth_resp = await client.post(
        f"/api/v1/payments/{payment_id}/authorize",
        headers=customer1_headers,
    )
    assert auth_resp.status_code == 200
    assert auth_resp.json()["status"] == "authorized"

    cap_resp = await client.post(
        f"/api/v1/payments/{payment_id}/capture",
        headers=customer1_headers,
    )
    assert cap_resp.status_code == 200
    assert cap_resp.json()["status"] == "captured"

    dup_cap = await client.post(
        f"/api/v1/payments/{payment_id}/capture",
        headers=customer1_headers,
    )
    assert dup_cap.status_code == 409

    order_resp = await client.get(f"/api/v1/orders/{order_id}", headers=customer1_headers)
    assert order_resp.status_code == 200
    assert order_resp.json()["payment_status"] == OrderPaymentStatus.PAID
    assert order_resp.json()["status"] == OrderStatus.PENDING

    other_cust = await client.get(f"/api/v1/payments/{payment_id}", headers=customer2_headers)
    assert other_cust.status_code == 404

    cust_admin = await client.get("/api/v1/admin/payments", headers=customer1_headers)
    assert cust_admin.status_code == 403

    support_list = await client.get("/api/v1/admin/payments", headers=support_headers)
    assert support_list.status_code == 200

    support_reconcile = await client.get(
        "/api/v1/admin/payments/reconciliation",
        headers=support_headers,
    )
    assert support_reconcile.status_code == 403

    admin_reconcile = await client.get(
        "/api/v1/admin/payments/reconciliation",
        headers=admin_headers,
    )
    assert admin_reconcile.status_code == 200
    assert admin_reconcile.json()["total_discrepancies"] == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_webhook_verification_deduplication_and_stale_event_protection(
    payments_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        SandboxPaymentProvider,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Verify webhook signature checks, capture verification, dedupe, and stale protection."""
    (
        client,
        _,
        sandbox_provider,
        admin_headers,
        _,
        customer1_headers,
        _,
        product_id,
    ) = payments_integration_env

    order = await _create_order_for_customer(
        client, admin_headers, customer1_headers, product_id
    )
    order_id = str(order["id"])

    intent_resp = await client.post(
        "/api/v1/payments/intent",
        headers=customer1_headers,
        json={
            "order_id": order_id,
            "payment_method_type": "card",
            "idempotency_key": f"wh-{uuid.uuid4().hex[:10]}",
        },
    )
    assert intent_resp.status_code == 201
    payment = intent_resp.json()
    payment_id = payment["id"]
    provider_payment_id = payment["provider_payment_id"]

    bad_sig = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=b"{}",
        headers={"X-Sandbox-Signature": "t=1,v1=bad"},
    )
    assert bad_sig.status_code == 401

    malformed = b"not-json"
    malformed_sig = sign_sandbox_webhook(malformed, _TEST_WEBHOOK_SECRET)
    bad_payload = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=malformed,
        headers={"X-Sandbox-Signature": malformed_sig},
    )
    assert bad_payload.status_code == 400

    # Simulate provider having captured the payment before webhook delivery.
    await sandbox_provider.capture_payment(
        provider_payment_id=provider_payment_id,
        amount=Decimal(str(payment["amount"])),
        currency=payment["currency"],
    )

    cap_event = json.dumps(
        {
            "event_id": f"evt_cap_{uuid.uuid4().hex[:8]}",
            "event_type": "payment.captured",
            "provider_payment_id": provider_payment_id,
            "provider_transaction_id": f"tx_wh_{uuid.uuid4().hex[:8]}",
            "amount": payment["amount"],
            "currency": payment["currency"],
        }
    ).encode("utf-8")
    cap_sig = sign_sandbox_webhook(cap_event, _TEST_WEBHOOK_SECRET)

    wh1 = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=cap_event,
        headers={"X-Sandbox-Signature": cap_sig},
    )
    assert wh1.status_code == 200
    assert wh1.json()["processing_status"] == "processed"

    wh_dup = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=cap_event,
        headers={"X-Sandbox-Signature": cap_sig},
    )
    assert wh_dup.status_code == 200
    assert wh_dup.json()["processing_status"] == "processed"

    # Stale out-of-order failure event must NOT revert captured payment.
    stale_fail = json.dumps(
        {
            "event_id": f"evt_fail_{uuid.uuid4().hex[:8]}",
            "event_type": "payment.failed",
            "provider_payment_id": provider_payment_id,
            "failure_code": "late_timeout",
        }
    ).encode("utf-8")
    stale_sig = sign_sandbox_webhook(stale_fail, _TEST_WEBHOOK_SECRET)

    wh_stale = await client.post(
        "/api/v1/payments/webhooks/sandbox",
        content=stale_fail,
        headers={"X-Sandbox-Signature": stale_sig},
    )
    assert wh_stale.status_code == 200
    assert wh_stale.json()["processing_status"] == "ignored"

    final_pay = await client.get(f"/api/v1/payments/{payment_id}", headers=customer1_headers)
    assert final_pay.status_code == 200
    assert final_pay.json()["status"] == "captured"
    assert len(final_pay.json()["transactions"]) == 2
