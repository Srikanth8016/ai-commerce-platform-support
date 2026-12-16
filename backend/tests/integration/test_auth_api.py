"""Integration tests for authentication, RBAC, and token lifecycle against PostgreSQL.

Run with live Docker Compose PostgreSQL (and migrations applied via alembic upgrade head):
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
from app.modules.users.constants import RoleName
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest_asyncio.fixture
async def auth_integration_env() -> AsyncIterator[tuple[AsyncClient, DatabaseManager, list[str]]]:
    """Provide an HTTPX AsyncClient backed by live PostgreSQL with per-test cleanup."""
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

    # Isolate integration tests from Redis rate-limit state while testing real PostgreSQL.
    no_redis_mgr = RedisManager()

    app = create_app(settings=settings)
    app.dependency_overrides[get_auth_redis_manager] = lambda: no_redis_mgr

    # Point global db_manager used by get_db_session to our initialized manager.
    from app.core import database as db_module

    original_engine = db_module.db_manager._engine
    original_factory = db_module.db_manager._session_factory
    db_module.db_manager._engine = db_mgr._engine
    db_module.db_manager._session_factory = db_mgr._session_factory

    created_emails: list[str] = []

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, db_mgr, created_emails
    finally:
        if created_emails:
            async with db_mgr.session() as cleanup_session:
                await cleanup_session.execute(
                    delete(User).where(User.email.in_(created_emails))
                )
        db_module.db_manager._engine = original_engine
        db_module.db_manager._session_factory = original_factory
        await db_mgr.close()


def _unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


async def _create_privileged_user(
    db_mgr: DatabaseManager,
    created_emails: list[str],
    *,
    role_name: str,
    password: str = "Priv!User#2026",
) -> str:
    email = _unique_email(role_name)
    created_emails.append(email)
    async with db_mgr.session() as session:
        repo = UserRepository(session)
        role = await repo.get_role_by_name(role_name)
        assert role is not None, f"Role {role_name} must be seeded via Alembic."
        user = await repo.create_user(
            email=email,
            password_hash=hash_password(password),
            first_name=role_name.title(),
            last_name="Tester",
            is_active=True,
            is_verified=True,
        )
        await repo.assign_role(user.id, role.id)
    return email


@pytest.mark.integration
@pytest.mark.asyncio
async def test_registration_duplicate_login_and_invalid_password(
    auth_integration_env: tuple[AsyncClient, DatabaseManager, list[str]],
) -> None:
    """Verify customer registration, duplicate 409, login, and invalid password 401."""
    client, _db_mgr, created_emails = auth_integration_env
    email = _unique_email("cust")
    created_emails.append(email)
    password = "Cust0mer!Pass#2026"

    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Asha",
            "last_name": "Patel",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["email"] == email
    assert reg_data["roles"] == ["customer"]
    assert "password_hash" not in reg_data

    dup_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Asha",
            "last_name": "Patel",
        },
    )
    assert dup_resp.status_code == 409

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Wrong!Password#999"},
    )
    assert bad_login.status_code == 401

    ok_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert ok_login.status_code == 200
    tokens = ok_login.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_refresh_rotation_reuse_logout_and_logout_all(
    auth_integration_env: tuple[AsyncClient, DatabaseManager, list[str]],
) -> None:
    """Verify refresh token rotation, reuse revocation, logout, and logout-all."""
    client, _db_mgr, created_emails = auth_integration_env
    email = _unique_email("rot")
    created_emails.append(email)
    password = "Rotat3!Pass#2026"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Ravi",
            "last_name": "Kumar",
        },
    )

    login_1 = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()

    refresh_1 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_1["refresh_token"]},
    )
    assert refresh_1.status_code == 200
    rotated_tokens = refresh_1.json()
    assert rotated_tokens["refresh_token"] != login_1["refresh_token"]

    # Reusing the old rotated refresh token must fail AND revoke the family.
    reuse_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_1["refresh_token"]},
    )
    assert reuse_resp.status_code == 401

    family_revoked_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated_tokens["refresh_token"]},
    )
    assert family_revoked_resp.status_code == 401

    # New login -> logout revokes that token.
    login_2 = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": login_2["refresh_token"]},
    )
    assert logout_resp.status_code == 200
    assert (
        await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_2["refresh_token"]},
        )
    ).status_code == 401

    # Multiple logins -> logout-all revokes all active refresh tokens.
    s1 = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()
    s2 = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()

    logout_all_resp = await client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {s1['access_token']}"},
    )
    assert logout_all_resp.status_code == 200

    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": s1["refresh_token"]})
    ).status_code == 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": s2["refresh_token"]})
    ).status_code == 401


@pytest.mark.integration
@pytest.mark.asyncio
async def test_profile_and_rbac_authorization_boundaries(
    auth_integration_env: tuple[AsyncClient, DatabaseManager, list[str]],
) -> None:
    """Verify /me, PATCH /me, and RBAC enforcement for customer, support_agent, and admin."""
    client, db_mgr, created_emails = auth_integration_env

    # Unauthenticated access is denied.
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (
        await client.patch("/api/v1/auth/me", json={"first_name": "Nope"})
    ).status_code == 401

    # Customer account.
    cust_email = _unique_email("rbac-cust")
    created_emails.append(cust_email)
    cust_pw = "Cust!Rbac#2026"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": cust_email,
            "password": cust_pw,
            "first_name": "Maya",
            "last_name": "Sen",
        },
    )
    cust_token = (
        await client.post("/api/v1/auth/login", json={"email": cust_email, "password": cust_pw})
    ).json()["access_token"]
    cust_headers = {"Authorization": f"Bearer {cust_token}"}

    me_resp = await client.get("/api/v1/auth/me", headers=cust_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == cust_email

    patch_resp = await client.patch(
        "/api/v1/auth/me",
        headers=cust_headers,
        json={"first_name": "MayaUpdated", "phone_number": "+14155550101"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["first_name"] == "MayaUpdated"
    assert patch_resp.json()["phone_number"] == "+14155550101"

    # Customer denied admin and support endpoints.
    assert (await client.get("/api/v1/auth/admin/test", headers=cust_headers)).status_code == 403
    assert (await client.get("/api/v1/auth/support/test", headers=cust_headers)).status_code == 403

    # Support agent allowed support endpoint, denied admin endpoint.
    support_email = await _create_privileged_user(
        db_mgr, created_emails, role_name=RoleName.SUPPORT_AGENT
    )
    support_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": support_email, "password": "Priv!User#2026"},
        )
    ).json()["access_token"]
    support_headers = {"Authorization": f"Bearer {support_token}"}

    assert (
        await client.get("/api/v1/auth/support/test", headers=support_headers)
    ).status_code == 200
    assert (
        await client.get("/api/v1/auth/admin/test", headers=support_headers)
    ).status_code == 403

    # Admin authorized for admin endpoint.
    admin_email = await _create_privileged_user(db_mgr, created_emails, role_name=RoleName.ADMIN)
    admin_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": "Priv!User#2026"},
        )
    ).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    admin_resp = await client.get("/api/v1/auth/admin/test", headers=admin_headers)
    assert admin_resp.status_code == 200
    assert "admin" in admin_resp.json()["roles"]
