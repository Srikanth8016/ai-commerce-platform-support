"""Redis-backed login rate limiting with deliberate fail-open behavior."""

import hashlib

from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import RateLimitExceededError
from app.core.logging import get_logger
from app.core.redis import RedisManager

logger = get_logger(__name__)


def _build_rate_limit_key(client_ip: str, email: str) -> str:
    email_digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:16]
    safe_ip = client_ip.strip() or "unknown"
    return f"auth:login_rl:{safe_ip}:{email_digest}"


async def enforce_login_rate_limit(
    *,
    redis_manager: RedisManager,
    settings: Settings,
    client_ip: str,
    email: str,
) -> None:
    """Enforce per-IP + email login attempt rate limit using Redis.

    Deliberate failure behavior: if Redis is uninitialized or temporarily
    unavailable, log a warning and fail-open so a transient Redis outage does
    not cause a total authentication blackout.
    """
    client = redis_manager.client
    if client is None:
        logger.warning("login_rate_limiter_skipped_redis_uninitialized")
        return

    key = _build_rate_limit_key(client_ip, email)
    window = settings.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS
    max_attempts = settings.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS

    try:
        attempts = await client.incr(key)
        if attempts == 1:
            await client.expire(key, window)
        if attempts > max_attempts:
            logger.warning("login_rate_limit_exceeded", max_attempts=max_attempts)
            raise RateLimitExceededError(
                "Too many login attempts. Please wait and try again later."
            )
    except RateLimitExceededError:
        raise
    except (RedisError, OSError) as exc:
        logger.warning(
            "login_rate_limiter_redis_unavailable_fail_open",
            exc_type=type(exc).__name__,
        )
