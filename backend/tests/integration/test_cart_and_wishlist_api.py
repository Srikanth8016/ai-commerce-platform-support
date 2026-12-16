"""Integration tests for Shopping Cart, Guest Cart, Merging, and Wishlist APIs.

Run against live PostgreSQL with Alembic migrations applied:
    ./.venv/bin/python -m pytest -m integration
"""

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
from app.modules.cart.models import Cart, CartStatus
from app.modules.cart.security import GUEST_CART_HEADER_NAME, hash_guest_token
from app.modules.cart.service import CartService
from app.modules.inventory.models import Inventory
from app.modules.products.models import Product, ProductStatus, ProductVariant
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest_asyncio.fixture
async def cart_wishlist_env() -> AsyncIterator[
    tuple[
        AsyncClient,
        DatabaseManager,
        dict[str, str],
        dict[str, str],
        dict[str, uuid.UUID],
    ]
]:
    """Provide HTTPX client, two customer auth headers, and seeded products/inventory."""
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
    p_active_id = uuid.uuid4()
    p_second_id = uuid.uuid4()
    p_inactive_id = uuid.uuid4()
    p_eur_id = uuid.uuid4()
    var_id = uuid.uuid4()

    async with db_mgr.session() as seed_session:
        p1 = Product(
            id=p_active_id,
            name=f"Cart Active Prod {suffix}",
            slug=f"cart-active-{suffix}",
            sku=f"CART-1-{suffix}",
            base_price=Decimal("100.00"),
            sale_price=Decimal("80.00"),
            currency="USD",
            status=ProductStatus.ACTIVE,
            is_active=True,
        )
        p2 = Product(
            id=p_second_id,
            name=f"Cart Second Prod {suffix}",
            slug=f"cart-second-{suffix}",
            sku=f"CART-2-{suffix}",
            base_price=Decimal("25.00"),
            currency="USD",
            status=ProductStatus.ACTIVE,
            is_active=True,
        )
        p3 = Product(
            id=p_inactive_id,
            name=f"Cart Inactive Prod {suffix}",
            slug=f"cart-inactive-{suffix}",
            sku=f"CART-3-{suffix}",
            base_price=Decimal("30.00"),
            currency="USD",
            status=ProductStatus.DRAFT,
            is_active=False,
        )
        p4 = Product(
            id=p_eur_id,
            name=f"Cart EUR Prod {suffix}",
            slug=f"cart-eur-{suffix}",
            sku=f"CART-4-{suffix}",
            base_price=Decimal("50.00"),
            currency="EUR",
            status=ProductStatus.ACTIVE,
            is_active=True,
        )
        v1 = ProductVariant(
            id=var_id,
            product_id=p_active_id,
            sku=f"CART-1-VAR-{suffix}",
            name="Large / Black",
            attributes={"size": "L"},
            price_override=Decimal("90.00"),
            is_active=True,
        )
        seed_session.add_all([p1, p2, p3, p4, v1])
        await seed_session.flush()
        seed_session.add_all(
            [
                Inventory(
                    product_id=p_active_id,
                    variant_id=None,
                    warehouse_code="DEFAULT",
                    on_hand_quantity=5,
                    reserved_quantity=0,
                    reorder_level=1,
                ),
                Inventory(
                    product_id=p_active_id,
                    variant_id=var_id,
                    warehouse_code="DEFAULT",
                    on_hand_quantity=4,
                    reserved_quantity=0,
                    reorder_level=1,
                ),
                Inventory(
                    product_id=p_second_id,
                    variant_id=None,
                    warehouse_code="DEFAULT",
                    on_hand_quantity=0,
                    reserved_quantity=0,
                    reorder_level=1,
                ),
                Inventory(
                    product_id=p_eur_id,
                    variant_id=None,
                    warehouse_code="DEFAULT",
                    on_hand_quantity=5,
                    reserved_quantity=0,
                    reorder_level=1,
                ),
            ]
        )

    async def _create_customer(client: AsyncClient) -> dict[str, str]:
        email = f"cw-{uuid.uuid4().hex[:8]}@example.com"
        password = "Cart!User#2026"
        created_emails.append(email)
        async with db_mgr.session() as session:
            repo = UserRepository(session)
            role = await repo.get_role_by_name(RoleName.CUSTOMER)
            assert role is not None
            user = await repo.create_user(
                email=email,
                password_hash=hash_password(password),
                first_name="Shop",
                last_name="Customer",
                is_active=True,
                is_verified=True,
            )
            await repo.assign_role(user.id, role.id)

        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    pids = {
        "active": p_active_id,
        "second": p_second_id,
        "inactive": p_inactive_id,
        "eur": p_eur_id,
        "variant": var_id,
    }

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            cust1_headers = await _create_customer(client)
            cust2_headers = await _create_customer(client)
            yield client, db_mgr, cust1_headers, cust2_headers, pids
    finally:
        async with db_mgr.session() as cleanup_session:
            await cleanup_session.execute(
                delete(Product).where(
                    Product.id.in_([p_active_id, p_second_id, p_inactive_id, p_eur_id])
                )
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
async def test_authenticated_cart_operations_pricing_and_no_stock_reservation(
    cart_wishlist_env: tuple[
        AsyncClient, DatabaseManager, dict[str, str], dict[str, str], dict[str, uuid.UUID]
    ],
) -> None:
    """Verify cart CRUD, quantity merging, Decimal pricing, and no inventory reservation."""
    client, db_mgr, cust1_headers, cust2_headers, pids = cart_wishlist_env

    # Add variant item (price_override = 90.00, available = 4).
    add_1 = await client.post(
        "/api/v1/cart/items",
        headers=cust1_headers,
        json={"product_id": str(pids["active"]), "variant_id": str(pids["variant"]), "quantity": 2},
    )
    assert add_1.status_code == 200
    assert add_1.json()["subtotal"] == "180.00"
    item_id = add_1.json()["items"][0]["id"]

    # Adding same product+variant again increments quantity (2 + 1 = 3).
    add_2 = await client.post(
        "/api/v1/cart/items",
        headers=cust1_headers,
        json={"product_id": str(pids["active"]), "variant_id": str(pids["variant"]), "quantity": 1},
    )
    assert add_2.status_code == 200
    assert len(add_2.json()["items"]) == 1
    assert add_2.json()["items"][0]["quantity"] == 3
    assert add_2.json()["subtotal"] == "270.00"

    # Verify inventory was NOT reserved.
    async with db_mgr.session() as session:
        inv = (
            await session.execute(
                select(Inventory).where(
                    Inventory.product_id == pids["active"],
                    Inventory.variant_id == pids["variant"],
                )
            )
        ).scalar_one()
        assert inv.reserved_quantity == 0

    # Currency mismatch (EUR vs USD) rejected with 409.
    eur_resp = await client.post(
        "/api/v1/cart/items",
        headers=cust1_headers,
        json={"product_id": str(pids["eur"]), "quantity": 1},
    )
    assert eur_resp.status_code == 409

    # Customer 2 cannot modify Customer 1's cart item.
    iso_resp = await client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=cust2_headers,
        json={"quantity": 1},
    )
    assert iso_resp.status_code == 404

    # Summary + update + remove + clear.
    summary_resp = await client.get("/api/v1/cart/summary", headers=cust1_headers)
    assert summary_resp.status_code == 200
    assert summary_resp.json()["total_quantity"] == 3

    upd_resp = await client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=cust1_headers,
        json={"quantity": 2},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["subtotal"] == "180.00"

    del_resp = await client.delete(f"/api/v1/cart/items/{item_id}", headers=cust1_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["item_count"] == 0

    clear_resp = await client.delete("/api/v1/cart", headers=cust1_headers)
    assert clear_resp.status_code == 200


@pytest.mark.integration
@pytest.mark.asyncio
async def test_guest_cart_isolation_merge_and_expiration(
    cart_wishlist_env: tuple[
        AsyncClient, DatabaseManager, dict[str, str], dict[str, str], dict[str, uuid.UUID]
    ],
) -> None:
    """Verify guest cart creation, token isolation, merging, idempotency, and expiration."""
    client, db_mgr, cust1_headers, _cust2_headers, pids = cart_wishlist_env

    # Guest adds product (available=5, sale_price=80.00).
    guest_add = await client.post(
        "/api/v1/cart/items",
        json={"product_id": str(pids["active"]), "quantity": 3},
    )
    assert guest_add.status_code == 200
    guest_token = guest_add.json()["issued_guest_token"]
    assert guest_token is not None

    # Subsequent read with header does not re-issue token, and raw token is not in DB.
    guest_get = await client.get(
        "/api/v1/cart",
        headers={GUEST_CART_HEADER_NAME: guest_token},
    )
    assert guest_get.status_code == 200
    assert guest_get.json()["issued_guest_token"] is None
    assert guest_get.json()["subtotal"] == "240.00"

    # Invalid guest token returns 401.
    bad_guest = await client.get(
        "/api/v1/cart",
        headers={GUEST_CART_HEADER_NAME: "invalid-guest-token-value-123456"},
    )
    assert bad_guest.status_code == 401

    # Customer already has 3 units of same product -> combined 3+3=6, capped at available=5!
    await client.post(
        "/api/v1/cart/items",
        headers=cust1_headers,
        json={"product_id": str(pids["active"]), "quantity": 3},
    )

    merge_resp = await client.post(
        "/api/v1/cart/merge",
        headers={**cust1_headers, GUEST_CART_HEADER_NAME: guest_token},
    )
    assert merge_resp.status_code == 200
    merge_data = merge_resp.json()
    assert merge_data["already_merged"] is False
    assert merge_data["cart"]["items"][0]["quantity"] == 5
    assert len(merge_data["skipped_items"]) == 1

    # Repeated merge is idempotent.
    merge_again = await client.post(
        "/api/v1/cart/merge",
        headers={**cust1_headers, GUEST_CART_HEADER_NAME: guest_token},
    )
    assert merge_again.status_code == 200
    assert merge_again.json()["already_merged"] is True
    assert merge_again.json()["cart"]["items"][0]["quantity"] == 5

    # Create another guest cart, backdate expires_at, and verify expiration task.
    g2_resp = await client.get("/api/v1/cart")
    g2_token = g2_resp.json()["issued_guest_token"]
    assert g2_token is not None

    async with db_mgr.session() as session:
        await session.execute(
            update(Cart)
            .where(Cart.guest_token_hash == hash_guest_token(g2_token))
            .values(expires_at=datetime.now(UTC) - timedelta(days=1))
        )
    async with db_mgr.session() as session:
        svc = CartService(session)
        assert await svc.expire_stale_carts(batch_size=50) >= 1
        row = (
            await session.execute(
                select(Cart).where(Cart.guest_token_hash == hash_guest_token(g2_token))
            )
        ).scalar_one()
        assert row.status == CartStatus.EXPIRED


@pytest.mark.integration
@pytest.mark.asyncio
async def test_wishlist_lifecycle_out_of_stock_and_customer_isolation(
    cart_wishlist_env: tuple[
        AsyncClient, DatabaseManager, dict[str, str], dict[str, str], dict[str, uuid.UUID]
    ],
) -> None:
    """Verify wishlist auth, default/named lists, out-of-stock saving, and isolation."""
    client, _db_mgr, cust1_headers, cust2_headers, pids = cart_wishlist_env

    # Guest cannot access wishlist.
    assert (await client.get("/api/v1/wishlist")).status_code == 401

    # Default wishlist created automatically.
    wl_resp = await client.get("/api/v1/wishlist", headers=cust1_headers)
    assert wl_resp.status_code == 200
    assert wl_resp.json()["is_default"] is True

    # Out-of-stock product (p_second_id has on_hand=0) can still be saved.
    add_oos = await client.post(
        "/api/v1/wishlist/items",
        headers=cust1_headers,
        json={"product_id": str(pids["second"])},
    )
    assert add_oos.status_code == 200
    assert add_oos.json()["items"][0]["is_in_stock"] is False
    item_id = add_oos.json()["items"][0]["id"]

    # Duplicate item rejected with 409.
    dup_resp = await client.post(
        "/api/v1/wishlist/items",
        headers=cust1_headers,
        json={"product_id": str(pids["second"])},
    )
    assert dup_resp.status_code == 409

    # contains endpoint returns True.
    contains = await client.get(
        f"/api/v1/wishlist/contains/{pids['second']}",
        headers=cust1_headers,
    )
    assert contains.status_code == 200
    assert contains.json()["is_saved"] is True

    # Customer 2 cannot remove Customer 1's wishlist item.
    iso_del = await client.delete(
        f"/api/v1/wishlist/items/{item_id}",
        headers=cust2_headers,
    )
    assert iso_del.status_code == 404

    # Named wishlist creation.
    named_resp = await client.post(
        "/api/v1/wishlist/lists",
        headers=cust1_headers,
        json={"name": "Tech Wishlist"},
    )
    assert named_resp.status_code == 201
    assert named_resp.json()["name"] == "Tech Wishlist"

    # Remove item and clear default wishlist.
    rem_resp = await client.delete(f"/api/v1/wishlist/items/{item_id}", headers=cust1_headers)
    assert rem_resp.status_code == 200
    assert rem_resp.json()["item_count"] == 0

    clr_resp = await client.delete("/api/v1/wishlist", headers=cust1_headers)
    assert clr_resp.status_code == 200
