"""Celery background task definitions for asynchronous RAG document ingestion."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from celery import Celery

from app.ai.embeddings.service import (
    EmbeddingService,
    SentenceTransformerEmbeddingProvider,
)
from app.ai.rag.service import KnowledgeIngestionService
from app.ai.rag.storage import LocalDocumentStorage
from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError

TRANSIENT_ERRORS = (ConnectionError, TimeoutError)


def build_rag_celery_app(settings: Settings | None = None) -> Celery:
    """Create configured Celery app reusing Settings.CELERY_* configuration."""
    active = settings or get_settings()
    app = Celery("ai_commerce_rag")
    app.conf.update(
        broker_url=active.CELERY_BROKER_URL.get_secret_value(),
        result_backend=active.CELERY_RESULT_BACKEND.get_secret_value(),
        task_soft_time_limit=active.CELERY_TASK_SOFT_TIME_LIMIT,
        task_time_limit=active.CELERY_TASK_TIME_LIMIT,
        task_always_eager=active.CELERY_TASK_ALWAYS_EAGER,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
    )
    return app


async def run_document_ingestion_job(
    *,
    document_id: uuid.UUID,
    storage_root: Path | None = None,
    embedding_service: EmbeddingService | None = None,
) -> str:
    """Execute async RAG ingestion inside a managed database session."""
    settings = get_settings()
    if db_manager.session_factory is None:
        db_manager.init(settings)

    root = storage_root or (Path("/tmp") / "rag_documents")
    storage = LocalDocumentStorage(root)
    embeddings = embedding_service or EmbeddingService(
        SentenceTransformerEmbeddingProvider()
    )

    assert db_manager.session_factory is not None
    async with db_manager.session_factory() as session:
        service = KnowledgeIngestionService(
            session=session,
            storage=storage,
            embeddings=embeddings,
        )
        res = await service.ingest_document(document_id)
        return res.processing_status.value


celery_app = build_rag_celery_app()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="rag.ingest_document",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def ingest_document_task(self: Any, document_id: str) -> str:
    """Ingest a registered knowledge document with bounded transient retries."""
    try:
        return asyncio.run(
            run_document_ingestion_job(document_id=uuid.UUID(document_id))
        )
    except (BadRequestError, ConflictError, NotFoundError, ValueError):
        # Permanent validation/lifecycle failures must not retry indefinitely.
        raise
    except TRANSIENT_ERRORS as exc:
        raise self.retry(exc=exc, countdown=min(60, 10 * (2**self.request.retries))) from exc
