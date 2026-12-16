"""Integration tests for Product and Category APIs against live PostgreSQL.

Run with live PostgreSQL and Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager
from app.core.redis import RedisManager
from app.main import create_app
from app.modules.auth.router import get_auth_redis_manager
from app.modules.auth.security import hash_password
from app.modules.categories.models import Category
from app.modules.products.models import Product
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest_asyncio.fixture
async def catalog_integration_env() -> AsyncIterator[
    tuple[AsyncClient, dict[str, str], dict[str, str], list[uuid.UUID], list[uuid.UUID]]
]:
    """Provide HTTPX client, admin/customer auth headers, and isolated DB cleanup."""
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
    created_product_ids: list[uuid.UUID] = []
    created_category_ids: list[uuid.UUID] = []

    async def _create_user_and_login(
        client: AsyncClient,
        role_name: str,
    ) -> dict[str, str]:
        email = f"{role_name}-{uuid.uuid4().hex[:8]}@example.com"
        password = "Cat!User#2026"
        created_emails.append(email)
        async with db_mgr.session() as session:
            repo = UserRepository(session)
            role = await repo.get_role_by_name(role_name)
            assert role is not None
            user = await repo.create_user(
                email=email,
                password_hash=hash_password(password),
                first_name=role_name.title(),
                last_name="Catalog",
                is_active=True,
                is_verified=True,
            )
            await repo.assign_role(user.id, role.id)

        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert resp.status_code == 200
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            admin_headers = await _create_user_and_login(client, RoleName.ADMIN)
            customer_headers = await _create_user_and_login(client, RoleName.CUSTOMER)
            yield (
                client,
                admin_headers,
                customer_headers,
                created_product_ids,
                created_category_ids,
            )
    finally:
        async with db_mgr.session() as cleanup_session:
            if created_product_ids:
                await cleanup_session.execute(
                    delete(Product).where(Product.id.in_(created_product_ids))
                )
            if created_category_ids:
                await cleanup_session.execute(
                    delete(Category).where(Category.id.in_(created_category_ids))
                )
            if created_emails:
                await cleanup_session.execute(
                    delete(User).where(User.email.in_(created_emails))
                )
        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_category_hierarchy_cycle_prevention_and_safe_delete(
    catalog_integration_env: tuple[
        AsyncClient, dict[str, str], dict[str, str], list[uuid.UUID], list[uuid.UUID]
    ],
) -> None:
    """Verify category creation, nested tree, cycle prevention, and RBAC."""
    client, admin_headers, customer_headers, _pids, cids = catalog_integration_env
    suffix = uuid.uuid4().hex[:6]

    # Customer cannot create categories.
    denied = await client.post(
        "/api/v1/categories",
        headers=customer_headers,
        json={"name": f"Denied-{suffix}"},
    )
    assert denied.status_code == 403

    # Admin creates parent -> child categories.
    parent_resp = await client.post(
        "/api/v1/categories",
        headers=admin_headers,
        json={"name": f"Electronics-{suffix}", "display_order": 1},
    )
    assert parent_resp.status_code == 201
    parent_id = uuid.UUID(parent_resp.json()["id"])
    cids.append(parent_id)

    child_resp = await client.post(
        "/api/v1/categories",
        headers=admin_headers,
        json={"name": f"Audio-{suffix}", "parent_id": str(parent_id), "display_order": 2},
    )
    assert child_resp.status_code == 201
    child_id = uuid.UUID(child_resp.json()["id"])
    cids.append(child_id)

    # Circular hierarchy (parent -> child -> parent) must fail with 400.
    cycle_resp = await client.patch(
        f"/api/v1/categories/{parent_id}",
        headers=admin_headers,
        json={"parent_id": str(child_id)},
    )
    assert cycle_resp.status_code == 400

    # Tree endpoint includes child nested under parent.
    tree_resp = await client.get("/api/v1/categories/tree")
    assert tree_resp.status_code == 200
    tree_nodes = {node["id"]: node for node in tree_resp.json()}
    assert str(parent_id) in tree_nodes
    assert any(c["id"] == str(child_id) for c in tree_nodes[str(parent_id)]["children"])

    # Deleting parent with child must deactivate instead of hard deleting.
    deact_resp = await client.delete(
        f"/api/v1/categories/{parent_id}",
        headers=admin_headers,
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["action"] == "deactivated"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_product_lifecycle_search_filtering_images_and_rbac(
    catalog_integration_env: tuple[
        AsyncClient, dict[str, str], dict[str, str], list[uuid.UUID], list[uuid.UUID]
    ],
) -> None:
    """Verify product CRUD, visibility, search, filtering, sorting, images, and RBAC."""
    client, admin_headers, customer_headers, pids, cids = catalog_integration_env
    suffix = uuid.uuid4().hex[:6]

    cat_resp = await client.post(
        "/api/v1/categories",
        headers=admin_headers,
        json={"name": f"Gear-{suffix}"},
    )
    assert cat_resp.status_code == 201
    cat_id = uuid.UUID(cat_resp.json()["id"])
    cids.append(cat_id)

    # Unauthenticated and customer cannot create products.
    assert (
        await client.post(
            "/api/v1/products",
            json={"name": "Nope", "sku": f"NO-{suffix}", "base_price": "10.00"},
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/products",
            headers=customer_headers,
            json={"name": "Nope", "sku": f"NO-{suffix}", "base_price": "10.00"},
        )
    ).status_code == 403

    # Create draft product and active product.
    draft_resp = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "name": f"Draft Speaker {suffix}",
            "sku": f"DRF-{suffix}",
            "brand": f"BrandA-{suffix}",
            "base_price": "99.00",
            "status": "draft",
            "category_ids": [str(cat_id)],
        },
    )
    assert draft_resp.status_code == 201
    draft_id = uuid.UUID(draft_resp.json()["id"])
    pids.append(draft_id)

    active_resp = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "name": f"Studio Headphones {suffix}",
            "sku": f"ACT-{suffix}",
            "brand": f"BrandB-{suffix}",
            "base_price": "249.50",
            "sale_price": "199.50",
            "status": "active",
            "is_featured": True,
            "category_ids": [str(cat_id)],
        },
    )
    assert active_resp.status_code == 201
    active_data = active_resp.json()
    active_id = uuid.UUID(active_data["id"])
    pids.append(active_id)

    # Duplicate SKU returns 409.
    dup_sku = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={"name": "Dup", "sku": f"ACT-{suffix}", "base_price": "10.00"},
    )
    assert dup_sku.status_code == 409

    # Customer cannot see draft product, can see active product by ID and slug.
    assert (
        await client.get(f"/api/v1/products/{draft_id}", headers=customer_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/products/{draft_id}", headers=admin_headers)
    ).status_code == 200
    assert (
        await client.get(
            f"/api/v1/products/slug/{active_data['slug']}",
            headers=customer_headers,
        )
    ).status_code == 200

    # Search, filter by category/price/featured, and paginate.
    list_resp = await client.get(
        "/api/v1/products",
        headers=customer_headers,
        params={
            "search": "Studio",
            "category_id": str(cat_id),
            "min_price": "200.00",
            "max_price": "300.00",
            "is_featured": "true",
            "sort_by": "base_price",
            "sort_order": "asc",
            "page": 1,
            "page_size": 10,
        },
    )
    assert list_resp.status_code == 200
    list_json = list_resp.json()
    assert list_json["total"] == 1
    assert list_json["items"][0]["id"] == str(active_id)

    # Category products endpoint returns active product only for customer.
    cat_prods = await client.get(
        f"/api/v1/categories/{cat_id}/products",
        headers=customer_headers,
    )
    assert cat_prods.status_code == 200
    assert cat_prods.json()["total"] == 1

    # Add primary image, list images, delete image.
    img_resp = await client.post(
        f"/api/v1/products/{active_id}/images",
        headers=admin_headers,
        json={
            "image_url": "https://cdn.example.com/studio.jpg",
            "alt_text": "Studio front",
            "is_primary": True,
        },
    )
    assert img_resp.status_code == 201
    img_id = img_resp.json()["id"]

    imgs_list = await client.get(f"/api/v1/products/{active_id}/images")
    assert imgs_list.status_code == 200
    assert len(imgs_list.json()) == 1

    del_img = await client.delete(
        f"/api/v1/products/{active_id}/images/{img_id}",
        headers=admin_headers,
    )
    assert del_img.status_code == 204

    # Archive product -> hidden from customer.
    arch_resp = await client.delete(
        f"/api/v1/products/{active_id}",
        headers=admin_headers,
    )
    assert arch_resp.status_code == 200
    assert arch_resp.json()["status"] == "archived"
    assert (
        await client.get(f"/api/v1/products/{active_id}", headers=customer_headers)
    ).status_code == 404
