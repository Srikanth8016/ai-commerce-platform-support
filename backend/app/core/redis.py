"""Asynchronous Redis client lifecycle management and health checking."""

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


class RedisManager:
    """Manages the async Redis client lifecycle."""

    def __init__(self) -> None:
        self._client: Redis | None = None

    @property
    def client(self) -> Redis | None:
        """Return the underlying async Redis client if initialized."""
        return self._client

    def init(self, settings: Settings) -> None:
        """Initialize the async Redis client from application settings."""
        if self._client is not None:
            return

        redis_cfg = settings.redis
        self._client = Redis.from_url(
            redis_cfg.url.get_secret_value(),
            decode_responses=True,
            socket_timeout=redis_cfg.socket_timeout,
            socket_connect_timeout=redis_cfg.socket_connect_timeout,
            health_check_interval=redis_cfg.health_check_interval,
        )
        logger.info("redis_client_initialized")

    async def close(self) -> None:
        """Close the async Redis client connection pool."""
        if self._client is None:
            return

        await self._client.aclose()
        self._client = None
        logger.info("redis_client_closed")

    def get_client(self) -> Redis:
        """Return an active async Redis client or raise ServiceUnavailableError."""
        if self._client is None:
            raise ServiceUnavailableError("Redis client is not initialized.")
        return self._client

    async def check_health(self) -> bool:
        """Verify Redis connectivity using PING."""
        if self._client is None:
            logger.warning("redis_health_check_uninitialized")
            return False

        try:
            result = await self._client.ping()
            return bool(result)
        except (RedisError, OSError) as exc:
            logger.warning(
                "redis_health_check_failed",
                exc_type=type(exc).__name__,
            )
            return False


redis_manager = RedisManager()


async def get_redis_client() -> Redis:
    """FastAPI dependency returning the initialized async Redis client."""
    return redis_manager.get_client()
