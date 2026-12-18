"""Idempotent RAG knowledge document registration and ingestion service."""

from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.service import EmbeddingService
from app.ai.rag.cache import RetrievalCache
from app.ai.rag.chunking import ChunkingConfig, chunk_document_text
from app.ai.rag.extraction import extract_document_text
from app.ai.rag.models import (
    KnowledgeDocumentRecord,
    KnowledgeDocumentStatus,
)
from app.ai.rag.repository import KnowledgeRepository
from app.ai.rag.schemas import (
    KnowledgeDocumentCreate,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
)
from app.ai.rag.storage import DocumentStoragePort, validate_upload_file
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger

logger = get_logger("app.ai.rag")


class KnowledgeIngestionService:
    """Manages knowledge document lifecycle, versioning, and pgvector indexing."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        storage: DocumentStoragePort,
        embeddings: EmbeddingService | None = None,
        chunking_config: ChunkingConfig | None = None,
        cache: RetrievalCache | None = None,
    ) -> None:
        self._session = session
        self._repo = KnowledgeRepository(session)
        self._storage = storage
        self._embeddings = embeddings
        self._chunking = chunking_config or ChunkingConfig()
        self._cache = cache

    async def register_document(
        self,
        *,
        payload: KnowledgeDocumentCreate,
        filename: str,
        content_type: str | None,
        content: bytes,
        actor_id: uuid.UUID,
    ) -> KnowledgeDocumentResponse:
        """Validate, store raw bytes outside PostgreSQL, and register metadata."""
        ext, mime = validate_upload_file(
            filename=filename,
            content_type=content_type,
            content=content,
        )
        doc_id = uuid.uuid4()
        storage_ref = await self._storage.save_bytes(
            document_id=doc_id,
            version=1,
            ext=ext,
            content=content,
        )
        record = KnowledgeDocumentRecord(
            id=doc_id,
            title=payload.title.strip(),
            original_filename=Path(filename).name,
            document_type=payload.document_type.strip(),
            mime_type=mime,
            file_size=len(content),
            storage_ref=storage_ref,
            source_owner=payload.source_owner.strip(),
            product_id=payload.product_id,
            version=1,
            active_version=None,
            is_published=payload.is_published,
            access_scope=payload.access_scope.value,
            processing_status=KnowledgeDocumentStatus.UPLOADED.value,
            created_by=actor_id,
        )
        await self._repo.add_document(record)
        await self._session.commit()
        logger.info(
            "rag.document_registered",
            document_id=str(record.id),
            document_type=record.document_type,
            actor_id=str(actor_id),
        )
        return KnowledgeDocumentResponse.model_validate(record)

    async def mark_pending(
        self, document_id: uuid.UUID
    ) -> KnowledgeDocumentResponse:
        """Transition an uploaded/failed document to pending for async ingestion."""
        doc = await self._repo.get_document(document_id, for_update=True)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        if doc.processing_status == KnowledgeDocumentStatus.ARCHIVED.value:
            raise ConflictError("Archived documents cannot be ingested.")
        doc.processing_status = KnowledgeDocumentStatus.PENDING.value
        doc.error_category = None
        doc.error_message = None
        await self._repo.save_document(doc)
        await self._session.commit()
        return KnowledgeDocumentResponse.model_validate(doc)

    async def ingest_document(
        self, document_id: uuid.UUID
    ) -> KnowledgeDocumentResponse:
        """Extract, chunk, embed, and index the current document version idempotently."""
        if self._embeddings is None:
            raise ConflictError("EmbeddingService is required to ingest documents.")

        doc = await self._repo.get_document(document_id, for_update=True)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        if doc.processing_status == KnowledgeDocumentStatus.ARCHIVED.value:
            raise ConflictError("Archived documents cannot be ingested.")

        target_version = doc.version
        if (
            doc.processing_status == KnowledgeDocumentStatus.INDEXED.value
            and doc.active_version == target_version
            and await self._repo.has_version_chunks(doc.id, target_version)
        ):
            return KnowledgeDocumentResponse.model_validate(doc)

        doc.processing_status = KnowledgeDocumentStatus.PROCESSING.value
        doc.error_category = None
        doc.error_message = None
        await self._repo.save_document(doc)

        try:
            raw_bytes = await self._storage.read_bytes(doc.storage_ref)
            ext = Path(doc.original_filename).suffix.lower()
            extracted = extract_document_text(content=raw_bytes, extension=ext)
            chunks = chunk_document_text(
                document_id=doc.id,
                document_version=target_version,
                text=extracted.text,
                config=self._chunking,
                base_metadata={
                    "title": doc.title,
                    "document_type": doc.document_type,
                    "source_owner": doc.source_owner,
                },
            )
            vectors = await self._embeddings.embed_batch([c.content for c in chunks])
            await self._repo.replace_version_chunks(
                doc=doc,
                version=target_version,
                chunks=chunks,
                vectors=vectors,
                embedding_model=self._embeddings.model_name,
                embedding_dimension=self._embeddings.dimension,
            )
            await self._repo.delete_obsolete_versions(
                document_id=doc.id, keep_version=target_version
            )
            doc.active_version = target_version
            doc.processing_status = KnowledgeDocumentStatus.INDEXED.value
            doc.embedding_model = self._embeddings.model_name
            doc.embedding_dimension = self._embeddings.dimension
            await self._repo.save_document(doc)
            await self._session.commit()
            if self._cache is not None:
                await self._cache.invalidate_all()
            logger.info(
                "rag.document_indexed",
                document_id=str(doc.id),
                version=target_version,
                chunk_count=len(chunks),
            )
            return KnowledgeDocumentResponse.model_validate(doc)
        except Exception as exc:
            await self._session.rollback()
            # Re-fetch and mark failed while preserving active_version & old chunks!
            failed_doc = await self._repo.get_document(document_id, for_update=True)
            if failed_doc is not None:
                failed_doc.processing_status = KnowledgeDocumentStatus.FAILED.value
                failed_doc.error_category = type(exc).__name__
                failed_doc.error_message = str(exc)[:1000]
                await self._repo.save_document(failed_doc)
                await self._session.commit()
            logger.warning(
                "rag.document_ingestion_failed",
                document_id=str(document_id),
                version=target_version,
                error_category=type(exc).__name__,
            )
            raise

    async def reprocess_document(
        self, document_id: uuid.UUID, *, actor_id: uuid.UUID
    ) -> KnowledgeDocumentResponse:
        """Increment version and re-ingest, preserving active_version on failure."""
        doc = await self._repo.get_document(document_id, for_update=True)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        if doc.processing_status == KnowledgeDocumentStatus.ARCHIVED.value:
            raise ConflictError("Archived documents cannot be reprocessed.")

        doc.version += 1
        doc.processing_status = KnowledgeDocumentStatus.PENDING.value
        doc.error_category = None
        doc.error_message = None
        await self._repo.save_document(doc)
        await self._session.commit()
        logger.info(
            "rag.document_reprocess_requested",
            document_id=str(doc.id),
            new_version=doc.version,
            actor_id=str(actor_id),
        )
        return await self.ingest_document(doc.id)

    async def list_documents(
        self,
        *,
        status: KnowledgeDocumentStatus | None = None,
        document_type: str | None = None,
        product_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> KnowledgeDocumentListResponse:
        items, total = await self._repo.list_documents(
            status=status,
            document_type=document_type,
            product_id=product_id,
            limit=limit,
            offset=offset,
        )
        return KnowledgeDocumentListResponse(
            items=[KnowledgeDocumentResponse.model_validate(d) for d in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_document(self, document_id: uuid.UUID) -> KnowledgeDocumentResponse:
        doc = await self._repo.get_document(document_id)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        return KnowledgeDocumentResponse.model_validate(doc)

    async def archive_document(
        self, document_id: uuid.UUID, *, actor_id: uuid.UUID
    ) -> KnowledgeDocumentResponse:
        doc = await self._repo.get_document(document_id, for_update=True)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        doc.processing_status = KnowledgeDocumentStatus.ARCHIVED.value
        doc.is_published = False
        await self._repo.save_document(doc)
        await self._session.commit()
        if self._cache is not None:
            await self._cache.invalidate_all()
        logger.info(
            "rag.document_archived",
            document_id=str(doc.id),
            actor_id=str(actor_id),
        )
        return KnowledgeDocumentResponse.model_validate(doc)

    async def delete_document(
        self, document_id: uuid.UUID, *, actor_id: uuid.UUID
    ) -> None:
        doc = await self._repo.get_document(document_id, for_update=True)
        if doc is None:
            raise NotFoundError("Knowledge document not found.")
        storage_ref = doc.storage_ref
        await self._repo.delete_document(doc)
        await self._session.commit()
        await self._storage.delete_object(storage_ref)
        if self._cache is not None:
            await self._cache.invalidate_all()
        logger.info(
            "rag.document_deleted",
            document_id=str(document_id),
            actor_id=str(actor_id),
        )
