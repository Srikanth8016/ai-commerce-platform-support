"""PostgreSQL integration tests for Product Reviews, Moderation, Votes, Reports & Ratings.

Run against live PostgreSQL with Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

import asyncio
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
from app.modules.products.models import Product, ProductStatus
from app.modules.reviews.models import (
    ProductReview,
    ReviewHelpfulVote,
    ReviewImage,
    ReviewModerationHistory,
    ReviewReport,
)
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest_asyncio.fixture
async def reviews_integration_env() -> AsyncIterator[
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
    """Provide HTTPX client, DB manager, role headers, and an active product."""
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
                name=f"Review Test Product {suffix}",
                slug=f"rev-test-prod-{suffix}",
                sku=f"REV-SKU-{suffix}",
                base_price=Decimal("45.00"),
                currency="USD",
                status=ProductStatus.ACTIVE,
                is_active=True,
            )
        )
        await seed_session.commit()

    async def _create_and_login(client: AsyncClient, role_name: str) -> dict[str, str]:
        email = f"rev-{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        created_emails.append(email)
        password = "Rev!Pass#2026"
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
        async with db_mgr.session() as cleanup:
            review_ids = list(
                (
                    await cleanup.execute(
                        select(ProductReview.id).where(ProductReview.product_id == product_id)
                    )
                )
                .scalars()
                .all()
            )
            if review_ids:
                await cleanup.execute(
                    delete(ReviewModerationHistory).where(
                        ReviewModerationHistory.review_id.in_(review_ids)
                    )
                )
                await cleanup.execute(
                    delete(ReviewReport).where(ReviewReport.review_id.in_(review_ids))
                )
                await cleanup.execute(
                    delete(ReviewHelpfulVote).where(
                        ReviewHelpfulVote.review_id.in_(review_ids)
                    )
                )
                await cleanup.execute(
                    delete(ReviewImage).where(ReviewImage.review_id.in_(review_ids))
                )
                await cleanup.execute(
                    delete(ProductReview).where(ProductReview.id.in_(review_ids))
                )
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
            if created_emails:
                await cleanup.execute(delete(User).where(User.email.in_(created_emails)))
            await cleanup.commit()

        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


async def _create_delivered_paid_order(
    client: AsyncClient,
    db_mgr: DatabaseManager,
    admin_headers: dict[str, str],
    customer_headers: dict[str, str],
    product_id: uuid.UUID,
) -> str:
    assert (
        await client.post(
            "/api/v1/inventory",
            headers=admin_headers,
            json={
                "product_id": str(product_id),
                "warehouse_code": f"WH-{uuid.uuid4().hex[:6].upper()}",
                "on_hand_quantity": 5,
                "reorder_level": 1,
            },
        )
    ).status_code == 201
    assert (
        await client.post(
            "/api/v1/cart/items",
            headers=customer_headers,
            json={"product_id": str(product_id), "quantity": 1},
        )
    ).status_code == 200
    co = await client.post(
        "/api/v1/orders/checkout",
        headers=customer_headers,
        json={
            "shipping_address": {
                "full_name": "Neha Sharma",
                "phone_number": "+14155550166",
                "line1": "800 Mission St",
                "city": "San Francisco",
                "state": "CA",
                "postal_code": "94103",
                "country": "US",
            },
            "idempotency_key": f"rev-ord-{uuid.uuid4().hex[:10]}",
        },
    )
    assert co.status_code == 201
    order_id = co.json()["id"]
    async with db_mgr.session() as session:
        await session.execute(
            update(Order)
            .where(Order.id == uuid.UUID(order_id))
            .values(
                status=OrderStatus.DELIVERED,
                payment_status=OrderPaymentStatus.PAID,
            )
        )
        await session.commit()
    return str(order_id)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_lifecycle_moderation_votes_reports_and_aggregation(
    reviews_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Verify verified purchase, moderation, votes, reports, aggregation, and RBAC."""
    (
        client,
        db_mgr,
        admin_headers,
        support_headers,
        customer1_headers,
        customer2_headers,
        product_id,
    ) = reviews_integration_env

    await _create_delivered_paid_order(
        client, db_mgr, admin_headers, customer1_headers, product_id
    )

    r1_resp = await client.post(
        f"/api/v1/products/{product_id}/reviews",
        headers=customer1_headers,
        json={
            "rating": 5,
            "title": "Excellent build",
            "comment": "Arrived quickly and works great.",
            "images": [
                {
                    "image_url": "https://cdn.example.com/review-photo-1.jpg",
                    "alt_text": "Unboxing",
                }
            ],
        },
    )
    assert r1_resp.status_code == 201
    r1_data = r1_resp.json()
    r1_id = r1_data["id"]
    assert r1_data["is_verified_purchase"] is True
    assert r1_data["moderation_status"] == "pending"
    assert r1_data["is_visible"] is False

    # Pending reviews must not appear publicly
    pub_empty = await client.get(f"/api/v1/products/{product_id}/reviews")
    assert pub_empty.status_code == 200
    assert pub_empty.json()["total"] == 0

    # Duplicate active review rejected
    dup_resp = await client.post(
        f"/api/v1/products/{product_id}/reviews",
        headers=customer1_headers,
        json={"rating": 4, "title": "Again", "comment": "Trying duplicate"},
    )
    assert dup_resp.status_code == 409

    # Customer 2 submits unverified review
    r2_resp = await client.post(
        f"/api/v1/products/{product_id}/reviews",
        headers=customer2_headers,
        json={"rating": 3, "title": "Looks fine", "comment": "Saw it in store."},
    )
    assert r2_resp.status_code == 201
    r2_id = r2_resp.json()["id"]
    assert r2_resp.json()["is_verified_purchase"] is False

    # Admin approves both
    assert (
        await client.post(f"/api/v1/admin/reviews/{r1_id}/approve", headers=admin_headers)
    ).status_code == 200
    assert (
        await client.post(f"/api/v1/admin/reviews/{r2_id}/approve", headers=admin_headers)
    ).status_code == 200

    # Rating summary & Product integration
    summary = await client.get(f"/api/v1/products/{product_id}/rating-summary")
    assert summary.status_code == 200
    sum_data = summary.json()
    assert sum_data["total_reviews"] == 2
    assert Decimal(sum_data["average_rating"]) == Decimal("4.00")
    assert sum_data["verified_purchase_count"] == 1
    assert sum_data["five_star_count"] == 1
    assert sum_data["three_star_count"] == 1

    prod_detail = await client.get(f"/api/v1/products/{product_id}")
    assert prod_detail.status_code == 200
    assert prod_detail.json()["review_count"] == 2
    assert Decimal(prod_detail.json()["average_rating"]) == Decimal("4.00")

    # Helpful voting
    self_vote = await client.post(
        f"/api/v1/reviews/{r1_id}/vote",
        headers=customer1_headers,
        json={"vote_type": "helpful"},
    )
    assert self_vote.status_code == 409

    v_help = await client.post(
        f"/api/v1/reviews/{r1_id}/vote",
        headers=customer2_headers,
        json={"vote_type": "helpful"},
    )
    assert v_help.status_code == 200
    assert v_help.json()["helpful_count"] == 1

    v_change = await client.post(
        f"/api/v1/reviews/{r1_id}/vote",
        headers=customer2_headers,
        json={"vote_type": "unhelpful"},
    )
    assert v_change.status_code == 200
    assert v_change.json()["helpful_count"] == 0
    assert v_change.json()["unhelpful_count"] == 1

    v_del = await client.delete(f"/api/v1/reviews/{r1_id}/vote", headers=customer2_headers)
    assert v_del.status_code == 200
    assert v_del.json()["unhelpful_count"] == 0

    # Reporting (must NOT auto-hide review)
    rep = await client.post(
        f"/api/v1/reviews/{r1_id}/report",
        headers=customer2_headers,
        json={"reason": "spam", "description": "Testing report"},
    )
    assert rep.status_code == 201
    report_id = rep.json()["id"]

    dup_rep = await client.post(
        f"/api/v1/reviews/{r1_id}/report",
        headers=customer2_headers,
        json={"reason": "spam"},
    )
    assert dup_rep.status_code == 409

    still_public = await client.get(f"/api/v1/reviews/{r1_id}")
    assert still_public.status_code == 200

    res_rep = await client.post(
        f"/api/v1/admin/reviews/reports/{report_id}/resolve",
        headers=admin_headers,
        json={"status": "dismissed", "resolution_notes": "Genuine review"},
    )
    assert res_rep.status_code == 200

    # Hide & restore
    assert (
        await client.post(
            f"/api/v1/admin/reviews/{r2_id}/hide",
            headers=admin_headers,
            json={"reason": "Temporarily hidden"},
        )
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/products/{product_id}/rating-summary")
    ).json()["total_reviews"] == 1
    assert (
        await client.post(f"/api/v1/admin/reviews/{r2_id}/restore", headers=admin_headers)
    ).status_code == 200

    # Customer 1 soft-deletes own review -> excluded from summary
    assert (
        await client.delete(f"/api/v1/reviews/{r1_id}", headers=customer1_headers)
    ).status_code == 204
    assert (
        await client.get(f"/api/v1/products/{product_id}/rating-summary")
    ).json()["total_reviews"] == 1

    # RBAC checks
    assert (
        await client.get("/api/v1/admin/reviews", headers=customer1_headers)
    ).status_code == 403
    assert (
        await client.get("/api/v1/admin/reviews", headers=support_headers)
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/reviews/{r2_id}/reject",
            headers=support_headers,
            json={"reason": "Support cannot reject"},
        )
    ).status_code == 403


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_duplicate_reviews_and_votes(
    reviews_integration_env: tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        uuid.UUID,
    ],
) -> None:
    """Concurrent duplicate reviews and concurrent votes yield 1 success and 1 conflict."""
    (
        client,
        _,
        admin_headers,
        _,
        customer1_headers,
        customer2_headers,
        product_id,
    ) = reviews_integration_env

    payload = {"rating": 5, "title": "Race test", "comment": "Concurrent submission test."}
    r1, r2 = await asyncio.gather(
        client.post(
            f"/api/v1/products/{product_id}/reviews",
            headers=customer1_headers,
            json=payload,
        ),
        client.post(
            f"/api/v1/products/{product_id}/reviews",
            headers=customer1_headers,
            json=payload,
        ),
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    review_id = r1.json()["id"] if r1.status_code == 201 else r2.json()["id"]

    assert (
        await client.post(f"/api/v1/admin/reviews/{review_id}/approve", headers=admin_headers)
    ).status_code == 200

    v1, v2 = await asyncio.gather(
        client.post(
            f"/api/v1/reviews/{review_id}/vote",
            headers=customer2_headers,
            json={"vote_type": "helpful"},
        ),
        client.post(
            f"/api/v1/reviews/{review_id}/vote",
            headers=customer2_headers,
            json={"vote_type": "helpful"},
        ),
    )
    assert sorted([v1.status_code, v2.status_code]) == [200, 409]
