"""Redis caching layer for RAG retrieval with scope/version isolation."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from redis.exceptions import RedisError

from app.ai.rag.retrieval_schemas import RetrievalFilter, RetrievalResponse, RetrievalStrategy
from app.core.logging import get_logger

logger = get_logger("app.ai.rag.cache")

_EPOCH_KEY = "rag:cache:epoch"


class RetrievalCache:
    """Safe, bounded-TTL Redis cache with graceful degradation on Redis failure."""

    def __init__(
        self,
        *,
        redis_client: Any | None = None,
        ttl_seconds: int = 300,
    ) -> None:
        self._redis = redis_client
        self._ttl_seconds = max(10, min(ttl_seconds, 3600))

    async def get_epoch(self) -> str:
        if self._redis is None:
            return "0"
        try:
            val = await self._redis.get(_EPOCH_KEY)
            return str(val) if val is not None else "0"
        except RedisError:
            return "0"

    async def invalidate_all(self) -> None:
        """Bump cache epoch on document publish, archive, update, or deletion."""
        if self._redis is None:
            return
        try:
            await self._redis.incr(_EPOCH_KEY)
        except RedisError as exc:
            logger.warning("rag.cache_invalidation_failed", error=str(exc))

    @staticmethod
    def build_key(
        *,
        normalized_query: str,
        strategy: RetrievalStrategy,
        filters: RetrievalFilter,
        embedding_model: str,
        top_k: int,
        epoch: str,
    ) -> str:
        payload = {
            "q": normalized_query,
            "s": strategy,
            "scope": filters.access_scope.value,
            "pub": filters.published_only,
            "pid": str(filters.product_id) if filters.product_id else None,
            "did": str(filters.document_id) if filters.document_id else None,
            "dtype": filters.document_type,
            "model": embedding_model,
            "k": top_k,
            "epoch": epoch,
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return f"rag:ret:{filters.access_scope.value}:{digest}"

    async def get(
        self,
        *,
        normalized_query: str,
        strategy: RetrievalStrategy,
        filters: RetrievalFilter,
        embedding_model: str,
        top_k: int,
    ) -> RetrievalResponse | None:
        if self._redis is None:
            return None
        try:
            epoch = await self.get_epoch()
            key = self.build_key(
                normalized_query=normalized_query,
                strategy=strategy,
                filters=filters,
                embedding_model=embedding_model,
                top_k=top_k,
                epoch=epoch,
            )
            raw = await self._redis.get(key)
            if not raw:
                return None
            return RetrievalResponse.model_validate_json(raw)
        except (RedisError, ValueError) as exc:
            logger.warning("rag.cache_get_failed", error=str(exc))
            return None

    async def set(
        self,
        *,
        normalized_query: str,
        strategy: RetrievalStrategy,
        filters: RetrievalFilter,
        embedding_model: str,
        top_k: int,
        response: RetrievalResponse,
    ) -> None:
        if self._redis is None:
            return
        try:
            epoch = await self.get_epoch()
            key = self.build_key(
                normalized_query=normalized_query,
                strategy=strategy,
                filters=filters,
                embedding_model=embedding_model,
                top_k=top_k,
                epoch=epoch,
            )
            await self._redis.set(
                key,
                response.model_dump_json(),
                ex=self._ttl_seconds,
            )
        except RedisError as exc:
            logger.warning("rag.cache_set_failed", error=str(exc))
