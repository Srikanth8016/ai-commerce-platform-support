"""Redis-backed short-term active conversation memory with graceful fallback."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from redis.exceptions import RedisError

from app.ai.memory.schemas import ShortTermMemorySnapshot
from app.core.logging import get_logger

logger = get_logger("app.ai.memory.short_term")


class ShortTermMemoryStore:
    """Stores bounded active-turn context in Redis with safe TTL and degradation."""

    def __init__(
        self,
        *,
        redis_client: Any | None = None,
        ttl_seconds: int = 3600,
        max_messages: int = 12,
    ) -> None:
        self._redis = redis_client
        self._ttl_seconds = max(60, min(ttl_seconds, 86400))
        self._max_messages = max(2, max_messages)

    @staticmethod
    def build_key(*, user_id: str, conversation_id: str) -> str:
        return f"ai:mem:st:{user_id}:{conversation_id}"

    async def get(
        self, *, user_id: str, conversation_id: str
    ) -> ShortTermMemorySnapshot | None:
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(
                self.build_key(user_id=user_id, conversation_id=conversation_id)
            )
            if not raw:
                return None
            return ShortTermMemorySnapshot.model_validate_json(raw)
        except (RedisError, ValueError) as exc:
            logger.warning("memory.short_term_get_failed", error=str(exc))
            return None

    async def upsert_turn(
        self,
        *,
        user_id: str,
        conversation_id: str,
        user_message: str,
        assistant_response: str | None = None,
        detected_intent: str | None = None,
        extracted_entities: dict[str, Any] | None = None,
        current_agent: str | None = None,
        pending_clarification: str | None = None,
        summary: str | None = None,
    ) -> ShortTermMemorySnapshot:
        existing = await self.get(user_id=user_id, conversation_id=conversation_id)
        messages = list(existing.recent_messages) if existing else []
        messages.append({"role": "user", "content": user_message[:500]})
        if assistant_response:
            messages.append({"role": "assistant", "content": assistant_response[:500]})
        messages = messages[-self._max_messages :]

        snapshot = ShortTermMemorySnapshot(
            conversation_id=conversation_id,
            user_id=user_id,
            recent_messages=messages,
            current_question=user_message[:500],
            detected_intent=detected_intent or (existing.detected_intent if existing else None),
            extracted_entities=extracted_entities
            or (existing.extracted_entities if existing else {}),
            current_agent=current_agent or (existing.current_agent if existing else None),
            pending_clarification=pending_clarification,
            summary=summary or (existing.summary if existing else None),
            updated_at=datetime.now(UTC),
        )

        if self._redis is not None:
            try:
                await self._redis.set(
                    self.build_key(user_id=user_id, conversation_id=conversation_id),
                    snapshot.model_dump_json(),
                    ex=self._ttl_seconds,
                )
            except RedisError as exc:
                logger.warning("memory.short_term_set_failed", error=str(exc))
        return snapshot

    async def clear_user_conversation(
        self, *, user_id: str, conversation_id: str
    ) -> bool:
        if self._redis is None:
            return True
        try:
            await self._redis.delete(
                self.build_key(user_id=user_id, conversation_id=conversation_id)
            )
            return True
        except RedisError as exc:
            logger.warning("memory.short_term_delete_failed", error=str(exc))
            return False
