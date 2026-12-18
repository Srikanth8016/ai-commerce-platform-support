"""Controlled conversation summarization and memory extraction service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.ai.embeddings.service import EmbeddingService
from app.ai.llm.exceptions import LLMProviderError, LLMResponseValidationError
from app.ai.llm.groq_client import GroqLLMService
from app.ai.memory.models import (
    ConversationSummaryRecord,
    CustomerMemoryRecord,
    MemoryCategory,
    MemoryConsentStatus,
    MemoryType,
)
from app.ai.memory.privacy import is_memory_permitted, is_safe_memory_content
from app.ai.memory.schemas import MemoryCandidate, MemoryExtractionOutput
from app.ai.prompts.registry import PromptRegistry, default_prompt_registry
from app.core.logging import get_logger

logger = get_logger("app.ai.memory.extraction")

_SINGULAR_PREF_CATEGORIES = frozenset(
    {
        MemoryCategory.LANGUAGE_PREFERENCE,
        MemoryCategory.COMMUNICATION_PREFERENCE,
    }
)


class MemoryWriteRepositoryPort(Protocol):
    """Repository interface for validated memory & summary persistence."""

    async def upsert_summary(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
        summary_text: str,
        main_topics: list[str],
        resolved_issues: list[str],
        pending_issues: list[str],
        referenced_ids: dict[str, object],
    ) -> ConversationSummaryRecord: ...

    async def add_or_supersede_memory(
        self,
        *,
        record: CustomerMemoryRecord,
        supersede_same_category: bool = False,
    ) -> tuple[CustomerMemoryRecord, bool]: ...


class MemoryExtractionService:
    """Extracts, filters, deduplicates, and persists permitted customer memories."""

    def __init__(
        self,
        *,
        repository: MemoryWriteRepositoryPort,
        llm_service: GroqLLMService | None = None,
        prompt_registry: PromptRegistry | None = None,
        embeddings: EmbeddingService | None = None,
        default_ttl_days: int = 90,
    ) -> None:
        self._repo = repository
        self._llm = llm_service
        self._prompts = prompt_registry or default_prompt_registry
        self._embeddings = embeddings
        self._default_ttl_days = max(1, default_ttl_days)

    async def extract_and_store(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
        messages: list[dict[str, str]],
        consent_granted: bool,
        referenced_ids: dict[str, object] | None = None,
    ) -> tuple[ConversationSummaryRecord | None, int]:
        if not messages:
            return None, 0

        safe_lines = [
            f"{m.get('role', 'user')}: {m.get('content', '')}"
            for m in messages
            if is_safe_memory_content(m.get("content", ""))
        ]
        if not safe_lines:
            return None, 0

        extracted = await self._extract_structured("\n".join(safe_lines))
        if not is_safe_memory_content(extracted.summary_text):
            return None, 0

        summary = await self._repo.upsert_summary(
            user_id=user_id,
            conversation_id=conversation_id,
            summary_text=extracted.summary_text,
            main_topics=extracted.main_topics,
            resolved_issues=extracted.resolved_issues,
            pending_issues=extracted.pending_issues,
            referenced_ids=referenced_ids or {},
        )

        stored_count = 0
        now = datetime.now(UTC)
        for cand in extracted.candidates:
            if not is_safe_memory_content(cand.content):
                continue
            if not is_memory_permitted(
                memory_type=cand.memory_type,
                consent_granted=consent_granted,
            ):
                continue

            ttl = cand.ttl_days or self._default_ttl_days
            expires_at = now + timedelta(days=ttl)
            vec: list[float] | None = None
            if self._embeddings is not None:
                vecs = await self._embeddings.embed_batch([cand.content])
                vec = vecs[0] if vecs else None

            rec = CustomerMemoryRecord(
                id=uuid.uuid4(),
                user_id=user_id,
                conversation_id=conversation_id,
                memory_type=cand.memory_type.value,
                category=cand.category.value,
                content=cand.content,
                structured_value=cand.structured_value,
                source_reference=f"conv:{conversation_id}",
                confidence=cand.confidence,
                consent_status=(
                    MemoryConsentStatus.GRANTED.value
                    if consent_granted
                    else MemoryConsentStatus.NOT_REQUIRED.value
                ),
                is_deleted=False,
                expires_at=expires_at,
                embedding=vec,
            )
            _, created = await self._repo.add_or_supersede_memory(
                record=rec,
                supersede_same_category=cand.category in _SINGULAR_PREF_CATEGORIES,
            )
            if created:
                stored_count += 1

        logger.info(
            "memory.extraction_completed",
            conversation_id=conversation_id,
            user_id=str(user_id),
            stored_count=stored_count,
        )
        return summary, stored_count

    async def _extract_structured(self, transcript: str) -> MemoryExtractionOutput:
        if self._llm is not None and self._llm.is_configured():
            try:
                spec = self._prompts.get("conversation_memory_extraction")
                msgs = spec.render_messages({"transcript": transcript[:3000]})
                return await self._llm.generate_structured(
                    schema=MemoryExtractionOutput,
                    messages=msgs,
                )
            except (LLMResponseValidationError, LLMProviderError, KeyError) as exc:
                logger.warning(
                    "memory.llm_extraction_fallback",
                    error_category=type(exc).__name__,
                )

        # Deterministic fallback extraction
        first_user = next(
            (
                line.split(":", 1)[1].strip()
                for line in transcript.splitlines()
                if line.startswith("user:")
            ),
            transcript[:200],
        )
        candidates: list[MemoryCandidate] = []
        lowered = transcript.lower()
        if "prefer" in lowered or "wireless" in lowered or "budget" in lowered:
            candidates.append(
                MemoryCandidate(
                    memory_type=MemoryType.LONG_TERM,
                    category=MemoryCategory.PRODUCT_PREFERENCE,
                    content=first_user[:240],
                    confidence=0.75,
                )
            )
        if "unresolved" in lowered or "still waiting" in lowered or "issue" in lowered:
            candidates.append(
                MemoryCandidate(
                    memory_type=MemoryType.EPISODIC,
                    category=MemoryCategory.UNRESOLVED_ISSUE,
                    content=first_user[:240],
                    confidence=0.80,
                )
            )
        return MemoryExtractionOutput(
            summary_text=f"Customer inquiry: {first_user[:300]}",
            main_topics=["customer_support"],
            candidates=candidates,
        )
