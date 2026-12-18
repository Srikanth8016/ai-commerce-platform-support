"""Centralized MemoryService with bounded retrieval, lifecycle, and graceful fallback."""

from __future__ import annotations

import contextlib
import time
import uuid
from typing import Any, Protocol

from redis.exceptions import RedisError

from app.ai.memory.models import (
    ConversationSummaryRecord,
    CustomerMemoryRecord,
    MemoryCategory,
    MemoryType,
)
from app.ai.memory.privacy import is_safe_memory_content
from app.ai.memory.schemas import (
    ConversationSummary,
    CustomerMemoryItem,
    MemoryContextBundle,
    MemoryDeleteResult,
)
from app.ai.memory.short_term import ShortTermMemoryStore
from app.core.exceptions import BadRequestError
from app.core.logging import get_logger

logger = get_logger("app.ai.memory.service")


class MemoryReadWriteRepoPort(Protocol):
    """Repository protocol for customer-scoped memory lifecycle operations."""

    async def get_latest_summary(
        self, *, user_id: uuid.UUID, conversation_id: str | None = None
    ) -> ConversationSummaryRecord | None: ...

    async def list_active_memories(
        self,
        *,
        user_id: uuid.UUID,
        memory_type: MemoryType | None = None,
        category: MemoryCategory | None = None,
        limit: int = 10,
    ) -> list[CustomerMemoryRecord]: ...

    async def update_memory_content(
        self,
        *,
        memory_id: uuid.UUID,
        user_id: uuid.UUID,
        new_content: str,
        source_reference: str,
    ) -> CustomerMemoryRecord | None: ...

    async def expire_stale_memories(self) -> int: ...

    async def delete_customer_memories(
        self,
        *,
        user_id: uuid.UUID,
        memory_id: uuid.UUID | None = None,
    ) -> tuple[int, int]: ...


class MemoryService:
    """Customer-isolated memory retrieval, caching, correction, and deletion."""

    def __init__(
        self,
        *,
        repository: MemoryReadWriteRepoPort | None = None,
        short_term_store: ShortTermMemoryStore | None = None,
        redis_client: Any | None = None,
        cache_ttl_seconds: int = 180,
    ) -> None:
        self._repo = repository
        self._short_term = short_term_store or ShortTermMemoryStore(
            redis_client=redis_client
        )
        self._redis = redis_client
        self._cache_ttl = max(30, min(cache_ttl_seconds, 1800))

    @staticmethod
    def _long_term_cache_key(user_id: uuid.UUID) -> str:
        return f"ai:mem:lt:{user_id}"

    async def load_context(
        self,
        *,
        user_id: str,
        conversation_id: str,
        max_memories: int = 6,
    ) -> MemoryContextBundle:
        """Load bounded customer-scoped memory; degrade gracefully on any backend error."""
        started = time.perf_counter()
        op_id = f"mem-{uuid.uuid4().hex[:8]}"
        try:
            parsed_uid = uuid.UUID(user_id)
        except ValueError:
            return MemoryContextBundle(memory_available=False)

        short_term = await self._short_term.get(
            user_id=user_id, conversation_id=conversation_id
        )

        if self._repo is None:
            return MemoryContextBundle(short_term=short_term, memory_available=True)

        cache_hit = False
        memories: list[CustomerMemoryItem] = []
        summary_model: ConversationSummary | None = None

        try:
            if self._redis is not None:
                try:
                    cached_raw = await self._redis.get(
                        self._long_term_cache_key(parsed_uid)
                    )
                    if cached_raw:
                        bundle = MemoryContextBundle.model_validate_json(cached_raw)
                        cache_hit = True
                        return bundle.model_copy(
                            update={"short_term": short_term, "cache_hit": True}
                        )
                except (RedisError, ValueError):
                    pass

            summary_rec = await self._repo.get_latest_summary(
                user_id=parsed_uid, conversation_id=conversation_id
            )
            if summary_rec is not None:
                summary_model = ConversationSummary.model_validate(summary_rec)

            raw_mems = await self._repo.list_active_memories(
                user_id=parsed_uid, limit=max_memories
            )
            memories = [
                CustomerMemoryItem.model_validate(m)
                for m in raw_mems
                if is_safe_memory_content(m.content)
            ]

            bundle = MemoryContextBundle(
                short_term=short_term,
                latest_summary=summary_model,
                memories=memories,
                cache_hit=False,
                memory_available=True,
            )
            if self._redis is not None:
                with contextlib.suppress(RedisError):
                    await self._redis.set(
                        self._long_term_cache_key(parsed_uid),
                        bundle.model_copy(update={"short_term": None}).model_dump_json(),
                        ex=self._cache_ttl,
                    )

            logger.info(
                "memory.context_loaded",
                operation_id=op_id,
                conversation_id=conversation_id,
                user_id=user_id,
                retrieval_count=len(memories),
                cache_hit=cache_hit,
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
            )
            return bundle
        except Exception as exc:
            logger.warning(
                "memory.context_load_degraded",
                operation_id=op_id,
                conversation_id=conversation_id,
                error_category=type(exc).__name__,
            )
            return MemoryContextBundle(
                short_term=short_term,
                memory_available=False,
            )

    async def record_turn(
        self,
        *,
        user_id: str,
        conversation_id: str,
        user_message: str,
        assistant_response: str | None = None,
        detected_intent: str | None = None,
        current_agent: str | None = None,
    ) -> None:
        if not is_safe_memory_content(user_message):
            return
        await self._short_term.upsert_turn(
            user_id=user_id,
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_response=assistant_response,
            detected_intent=detected_intent,
            current_agent=current_agent,
        )

    async def correct_memory(
        self,
        *,
        user_id: uuid.UUID,
        memory_id: uuid.UUID,
        new_content: str,
        source_reference: str,
    ) -> CustomerMemoryItem | None:
        if not is_safe_memory_content(new_content):
            raise BadRequestError("Corrected memory contains disallowed content.")
        if self._repo is None:
            return None
        updated = await self._repo.update_memory_content(
            memory_id=memory_id,
            user_id=user_id,
            new_content=new_content,
            source_reference=source_reference,
        )
        await self._invalidate_user_cache(user_id)
        return CustomerMemoryItem.model_validate(updated) if updated else None

    async def delete_customer_memory(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str | None = None,
        memory_id: uuid.UUID | None = None,
    ) -> MemoryDeleteResult:
        if self._repo is None:
            return MemoryDeleteResult(
                deleted_count=0,
                summaries_deleted=0,
                cache_cleared=False,
                confirmed=False,
            )
        mem_del, sum_del = await self._repo.delete_customer_memories(
            user_id=user_id, memory_id=memory_id
        )
        cache_ok = await self._invalidate_user_cache(user_id)
        if conversation_id:
            st_ok = await self._short_term.clear_user_conversation(
                user_id=str(user_id), conversation_id=conversation_id
            )
            cache_ok = cache_ok and st_ok

        logger.info(
            "memory.customer_deleted",
            user_id=str(user_id),
            deleted_count=mem_del,
            summaries_deleted=sum_del,
            cache_cleared=cache_ok,
        )
        return MemoryDeleteResult(
            deleted_count=mem_del,
            summaries_deleted=sum_del,
            cache_cleared=cache_ok,
            confirmed=True,
        )

    async def _invalidate_user_cache(self, user_id: uuid.UUID) -> bool:
        if self._redis is None:
            return True
        try:
            await self._redis.delete(self._long_term_cache_key(user_id))
            return True
        except RedisError:
            return False
