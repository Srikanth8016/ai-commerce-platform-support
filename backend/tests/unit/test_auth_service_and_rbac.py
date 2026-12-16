"""Unit tests for AuthService token rotation/revocation, RBAC, and rate limiting."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import (
    ForbiddenError,
    RateLimitExceededError,
    UnauthorizedError,
)
from app.core.redis import RedisManager
from app.modules.auth.dependencies import (
    require_authenticated_user,
    require_permissions,
    require_roles,
)
from app.modules.auth.rate_limit import enforce_login_rate_limit
from app.modules.auth.service import AuthService


def _fake_user(
    *,
    roles: list[str],
    permissions: list[str],
    is_active: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        email="user@example.com",
        is_active=is_active,
        role_names=roles,
        permission_names=permissions,
    )


@pytest.mark.asyncio
async def test_rotate_refresh_token_success_and_reuse_revokes_family(
    test_settings: Settings,
) -> None:
    """Verify valid rotation issues new pair and reuse revokes the token family."""
    session = AsyncMock()
    service = AuthService(session=session, settings=test_settings)

    user = _fake_user(roles=["customer"], permissions=["profile:read"])
    family_id = uuid.uuid4()
    active_record = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user.id,
        family_id=family_id,
        expires_at=datetime.now(UTC) + timedelta(days=5),
        revoked_at=None,
        replaced_by_token_id=None,
    )
    new_record = SimpleNamespace(id=uuid.uuid4())

    service._tokens = MagicMock()
    service._tokens.get_by_token_hash = AsyncMock(return_value=active_record)
    service._tokens.create = AsyncMock(return_value=new_record)
    service._tokens.mark_rotated = AsyncMock()
    service._tokens.revoke_family = AsyncMock(return_value=2)
    service._users = MagicMock()
    service._users.get_by_id = AsyncMock(return_value=user)

    pair = await service.rotate_refresh_token("raw-refresh-token-value-123456")
    assert pair.access_token
    assert pair.refresh_token
    service._tokens.mark_rotated.assert_awaited_once()

    reused_record = SimpleNamespace(
        id=active_record.id,
        user_id=user.id,
        family_id=family_id,
        expires_at=datetime.now(UTC) + timedelta(days=5),
        revoked_at=datetime.now(UTC),
        replaced_by_token_id=new_record.id,
    )
    service._tokens.get_by_token_hash = AsyncMock(return_value=reused_record)

    with pytest.raises(UnauthorizedError, match="reuse"):
        await service.rotate_refresh_token("raw-refresh-token-value-123456")
    service._tokens.revoke_family.assert_awaited_once()


@pytest.mark.asyncio
async def test_revoke_single_and_all_user_tokens(test_settings: Settings) -> None:
    """Verify single-token revocation and logout-all revocation."""
    session = AsyncMock()
    service = AuthService(session=session, settings=test_settings)
    user_id = uuid.uuid4()
    record = SimpleNamespace(id=uuid.uuid4(), user_id=user_id, revoked_at=None)

    service._tokens = MagicMock()
    service._tokens.get_by_token_hash = AsyncMock(return_value=record)
    service._tokens.revoke_token = AsyncMock()
    service._tokens.revoke_all_for_user = AsyncMock(return_value=3)

    await service.revoke_refresh_token("some-refresh-token-value-12345")
    service._tokens.revoke_token.assert_awaited_once_with(record)

    count = await service.revoke_all_user_tokens(user_id)
    assert count == 3
    service._tokens.revoke_all_for_user.assert_awaited_once_with(user_id)


@pytest.mark.asyncio
async def test_rbac_role_and_permission_dependencies() -> None:
    """Verify require_roles, require_permissions, and inactive user handling."""
    customer = _fake_user(roles=["customer"], permissions=["profile:read"])
    admin = _fake_user(
        roles=["admin"],
        permissions=["profile:read", "admin:dashboard:read"],
    )
    inactive = _fake_user(roles=["admin"], permissions=[], is_active=False)

    with pytest.raises(UnauthorizedError):
        await require_authenticated_user(inactive)  # type: ignore[arg-type]

    admin_only = require_roles("admin")
    assert await admin_only(admin) is admin  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await admin_only(customer)  # type: ignore[arg-type]

    need_dash = require_permissions("admin:dashboard:read")
    assert await need_dash(admin) is admin  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await need_dash(customer)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_login_rate_limiter_blocks_excess_and_fails_open_on_redis_error(
    test_settings: Settings,
) -> None:
    """Verify Redis rate limit enforcement and deliberate fail-open on Redis outage."""
    redis_mgr = RedisManager()
    fake_client = MagicMock()
    fake_client.incr = AsyncMock(return_value=test_settings.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS + 1)
    fake_client.expire = AsyncMock()
    redis_mgr._client = fake_client

    with pytest.raises(RateLimitExceededError):
        await enforce_login_rate_limit(
            redis_manager=redis_mgr,
            settings=test_settings,
            client_ip="127.0.0.1",
            email="user@example.com",
        )

    fake_client.incr.side_effect = RedisError("connection refused")
    await enforce_login_rate_limit(
        redis_manager=redis_mgr,
        settings=test_settings,
        client_ip="127.0.0.1",
        email="user@example.com",
    )
