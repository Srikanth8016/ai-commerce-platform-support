"""Celery background task for idempotent conversation summarization & memory extraction."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from app.ai.memory.extraction import MemoryExtractionService
from app.ai.memory.repository import MemoryRepository
from app.ai.rag.tasks import TRANSIENT_ERRORS, celery_app
from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import BadRequestError


async def run_memory_extraction_job(
    *,
    user_id: uuid.UUID,
    conversation_id: str,
    messages: list[dict[str, str]],
    consent_granted: bool,
) -> int:
    """Run summarization and memory extraction inside an async DB transaction."""
    settings = get_settings()
    if db_manager.session_factory is None:
        db_manager.init(settings)

    assert db_manager.session_factory is not None
    async with db_manager.session_factory() as session:
        repo = MemoryRepository(session)
        extractor = MemoryExtractionService(repository=repo)
        _, stored = await extractor.extract_and_store(
            user_id=user_id,
            conversation_id=conversation_id,
            messages=messages,
            consent_granted=consent_granted,
        )
        await session.commit()
        return stored


@celery_app.task(  # type: ignore[untyped-decorator]
    name="memory.summarize_and_extract",
    bind=True,
    max_retries=3,
    default_retry_delay=15,
)
def summarize_and_extract_memory_task(
    self: Any,
    user_id: str,
    conversation_id: str,
    messages: list[dict[str, str]],
    consent_granted: bool = False,
) -> int:
    """Idempotent Celery task for background conversation memory extraction."""
    try:
        return asyncio.run(
            run_memory_extraction_job(
                user_id=uuid.UUID(user_id),
                conversation_id=conversation_id,
                messages=messages,
                consent_granted=consent_granted,
            )
        )
    except (BadRequestError, ValueError):
        raise
    except TRANSIENT_ERRORS as exc:
        raise self.retry(exc=exc, countdown=min(60, 15 * (2**self.request.retries))) from exc
