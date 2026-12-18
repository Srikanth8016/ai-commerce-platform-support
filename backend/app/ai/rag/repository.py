"""Async pgvector repository and KnowledgeRetrieverPort implementation."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agents.product.schemas import KnowledgeDocument, KnowledgeSearchResult
from app.ai.embeddings.service import EmbeddingService
from app.ai.rag.models import (
    KnowledgeAccessScope,
    KnowledgeChunkRecord,
    KnowledgeDocumentRecord,
    KnowledgeDocumentStatus,
)
from app.ai.rag.schemas import TextChunk


class KnowledgeRepository:
    """Persistence layer for knowledge documents and pgvector-indexed chunks."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_document(self, doc: KnowledgeDocumentRecord) -> KnowledgeDocumentRecord:
        self._session.add(doc)
        await self._session.flush()
        return doc

    async def get_document(
        self, document_id: uuid.UUID, *, for_update: bool = False
    ) -> KnowledgeDocumentRecord | None:
        stmt = select(KnowledgeDocumentRecord).where(
            KnowledgeDocumentRecord.id == document_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_documents(
        self,
        *,
        status: KnowledgeDocumentStatus | None = None,
        document_type: str | None = None,
        product_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[KnowledgeDocumentRecord], int]:
        conditions: list[Any] = []
        if status is not None:
            conditions.append(KnowledgeDocumentRecord.processing_status == status.value)
        if document_type is not None:
            conditions.append(KnowledgeDocumentRecord.document_type == document_type)
        if product_id is not None:
            conditions.append(KnowledgeDocumentRecord.product_id == product_id)

        total_stmt = (
            select(func.count())
            .select_from(KnowledgeDocumentRecord)
            .where(*conditions)
        )
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(KnowledgeDocumentRecord)
            .where(*conditions)
            .order_by(KnowledgeDocumentRecord.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().all())
        return items, total

    async def save_document(self, doc: KnowledgeDocumentRecord) -> KnowledgeDocumentRecord:
        self._session.add(doc)
        await self._session.flush()
        return doc

    async def delete_document(self, doc: KnowledgeDocumentRecord) -> None:
        await self._session.delete(doc)
        await self._session.flush()

    async def has_version_chunks(
        self, document_id: uuid.UUID, version: int
    ) -> bool:
        stmt = (
            select(func.count())
            .select_from(KnowledgeChunkRecord)
            .where(
                KnowledgeChunkRecord.document_id == document_id,
                KnowledgeChunkRecord.document_version == version,
            )
        )
        return int((await self._session.execute(stmt)).scalar_one()) > 0

    async def replace_version_chunks(
        self,
        *,
        doc: KnowledgeDocumentRecord,
        version: int,
        chunks: list[TextChunk],
        vectors: list[list[float]],
        embedding_model: str,
        embedding_dimension: int,
    ) -> None:
        """Idempotently replace chunks for (document_id, version) within transaction."""
        await self._session.execute(
            delete(KnowledgeChunkRecord).where(
                KnowledgeChunkRecord.document_id == doc.id,
                KnowledgeChunkRecord.document_version == version,
            )
        )
        for chunk, vec in zip(chunks, vectors, strict=True):
            self._session.add(
                KnowledgeChunkRecord(
                    id=chunk.chunk_id,
                    document_id=doc.id,
                    document_version=version,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    heading=chunk.heading,
                    token_count=chunk.token_count,
                    char_count=chunk.char_count,
                    product_id=doc.product_id,
                    is_published=doc.is_published,
                    access_scope=doc.access_scope,
                    embedding_model=embedding_model,
                    embedding_dimension=embedding_dimension,
                    embedding=vec,
                    metadata_json=chunk.metadata,
                )
            )
        await self._session.flush()

    async def delete_obsolete_versions(
        self, *, document_id: uuid.UUID, keep_version: int
    ) -> None:
        """Remove chunks belonging to superseded versions after successful indexing."""
        await self._session.execute(
            delete(KnowledgeChunkRecord).where(
                KnowledgeChunkRecord.document_id == document_id,
                KnowledgeChunkRecord.document_version != keep_version,
            )
        )
        await self._session.flush()

    async def search_similar_chunks(
        self,
        *,
        query_vector: list[float],
        embedding_model: str,
        product_id: uuid.UUID | None = None,
        document_id: uuid.UUID | None = None,
        document_type: str | None = None,
        access_scope: KnowledgeAccessScope = KnowledgeAccessScope.PUBLIC,
        published_only: bool = True,
        limit: int = 5,
    ) -> list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]]:
        """Query pgvector cosine distance across active indexed document versions."""
        distance_expr = KnowledgeChunkRecord.embedding.cosine_distance(query_vector)
        conditions: list[Any] = [
            KnowledgeChunkRecord.embedding_model == embedding_model,
            KnowledgeChunkRecord.access_scope == access_scope.value,
            KnowledgeDocumentRecord.processing_status
            == KnowledgeDocumentStatus.INDEXED.value,
            KnowledgeDocumentRecord.active_version
            == KnowledgeChunkRecord.document_version,
        ]
        if published_only:
            conditions.append(KnowledgeChunkRecord.is_published.is_(True))
            conditions.append(KnowledgeDocumentRecord.is_published.is_(True))
        if product_id is not None:
            conditions.append(KnowledgeChunkRecord.product_id == product_id)
        if document_id is not None:
            conditions.append(KnowledgeChunkRecord.document_id == document_id)
        if document_type is not None:
            conditions.append(KnowledgeDocumentRecord.document_type == document_type)

        stmt = (
            select(
                KnowledgeChunkRecord,
                KnowledgeDocumentRecord,
                (1.0 - distance_expr).label("similarity"),
            )
            .join(
                KnowledgeDocumentRecord,
                KnowledgeDocumentRecord.id == KnowledgeChunkRecord.document_id,
            )
            .where(*conditions)
            .order_by(distance_expr.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [(row[0], row[1], float(row[2])) for row in rows]

    async def search_keyword_chunks(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        document_id: uuid.UUID | None = None,
        document_type: str | None = None,
        access_scope: KnowledgeAccessScope = KnowledgeAccessScope.PUBLIC,
        published_only: bool = True,
        limit: int = 10,
    ) -> list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]]:
        """Query PostgreSQL full-text search across active indexed document versions."""
        ts_vector = func.to_tsvector("english", KnowledgeChunkRecord.content)
        ts_query = func.plainto_tsquery("english", query)
        rank_expr = func.ts_rank_cd(ts_vector, ts_query)

        conditions: list[Any] = [
            ts_vector.op("@@")(ts_query),
            KnowledgeChunkRecord.access_scope == access_scope.value,
            KnowledgeDocumentRecord.processing_status
            == KnowledgeDocumentStatus.INDEXED.value,
            KnowledgeDocumentRecord.active_version
            == KnowledgeChunkRecord.document_version,
        ]
        if published_only:
            conditions.append(KnowledgeChunkRecord.is_published.is_(True))
            conditions.append(KnowledgeDocumentRecord.is_published.is_(True))
        if product_id is not None:
            conditions.append(KnowledgeChunkRecord.product_id == product_id)
        if document_id is not None:
            conditions.append(KnowledgeChunkRecord.document_id == document_id)
        if document_type is not None:
            conditions.append(KnowledgeDocumentRecord.document_type == document_type)

        stmt = (
            select(
                KnowledgeChunkRecord,
                KnowledgeDocumentRecord,
                rank_expr.label("rank_score"),
            )
            .join(
                KnowledgeDocumentRecord,
                KnowledgeDocumentRecord.id == KnowledgeChunkRecord.document_id,
            )
            .where(*conditions)
            .order_by(rank_expr.desc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [(row[0], row[1], float(row[2])) for row in rows]


class PgVectorKnowledgeRetriever:
    """Implements ProductAgent KnowledgeRetrieverPort using pgvector + EmbeddingService."""

    def __init__(
        self,
        *,
        repository: KnowledgeRepository,
        embeddings: EmbeddingService,
    ) -> None:
        self._repo = repository
        self._embeddings = embeddings

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult:
        vectors = await self._embeddings.embed_batch([query])
        if not vectors:
            return KnowledgeSearchResult(documents=[], source_references=[])
        hits = await self._repo.search_similar_chunks(
            query_vector=vectors[0],
            embedding_model=self._embeddings.model_name,
            product_id=product_id,
            access_scope=KnowledgeAccessScope.PUBLIC,
            published_only=True,
            limit=limit,
        )
        docs = [
            KnowledgeDocument(
                doc_id=str(doc.id),
                title=doc.title,
                content=chunk.content,
                source_ref=f"kb:{doc.id}:v{chunk.document_version}#c{chunk.chunk_index}",
                product_id=doc.product_id,
                is_published=doc.is_published,
                visibility=doc.access_scope,
                score=score,
                metadata=chunk.metadata_json,
            )
            for chunk, doc, score in hits
        ]
        return KnowledgeSearchResult(
            documents=docs,
            source_references=[d.source_ref for d in docs],
            backend_available=True,
        )
