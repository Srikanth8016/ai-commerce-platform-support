"""Isolated unit tests for Phase 8.1 RAG Knowledge Base Ingestion Pipeline."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.ai.embeddings.service import (
    DeterministicFakeEmbeddingProvider,
    EmbeddingService,
)
from app.ai.rag.chunking import ChunkingConfig, chunk_document_text
from app.ai.rag.extraction import extract_document_text, normalize_text
from app.ai.rag.models import (
    KnowledgeAccessScope,
    KnowledgeChunkRecord,
    KnowledgeDocumentRecord,
    KnowledgeDocumentStatus,
)
from app.ai.rag.schemas import KnowledgeDocumentCreate, TextChunk
from app.ai.rag.service import KnowledgeIngestionService
from app.ai.rag.storage import LocalDocumentStorage, validate_upload_file
from app.ai.rag.tasks import ingest_document_task
from app.core.exceptions import BadRequestError, NotFoundError


class _FakeAsyncSession:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class _InMemoryKnowledgeRepo:
    def __init__(self) -> None:
        self.docs: dict[uuid.UUID, KnowledgeDocumentRecord] = {}
        self.chunks: dict[tuple[uuid.UUID, int, int], KnowledgeChunkRecord] = {}

    async def add_document(self, doc: KnowledgeDocumentRecord) -> KnowledgeDocumentRecord:
        now = datetime.now(UTC)
        doc.created_at = now
        doc.updated_at = now
        self.docs[doc.id] = doc
        return doc

    async def get_document(
        self, document_id: uuid.UUID, *, for_update: bool = False
    ) -> KnowledgeDocumentRecord | None:
        del for_update
        return self.docs.get(document_id)

    async def save_document(self, doc: KnowledgeDocumentRecord) -> KnowledgeDocumentRecord:
        doc.updated_at = datetime.now(UTC)
        self.docs[doc.id] = doc
        return doc

    async def delete_document(self, doc: KnowledgeDocumentRecord) -> None:
        self.docs.pop(doc.id, None)
        for key in [k for k in self.chunks if k[0] == doc.id]:
            self.chunks.pop(key, None)

    async def has_version_chunks(self, document_id: uuid.UUID, version: int) -> bool:
        return any(k[0] == document_id and k[1] == version for k in self.chunks)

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
        for key in [k for k in self.chunks if k[0] == doc.id and k[1] == version]:
            self.chunks.pop(key, None)
        for chunk, vec in zip(chunks, vectors, strict=True):
            self.chunks[(doc.id, version, chunk.chunk_index)] = KnowledgeChunkRecord(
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

    async def delete_obsolete_versions(
        self, *, document_id: uuid.UUID, keep_version: int
    ) -> None:
        for key in [
            k for k in self.chunks if k[0] == document_id and k[1] != keep_version
        ]:
            self.chunks.pop(key, None)


class _WrongDimProvider:
    model_name = "bad-dim-model"
    dimension = 384

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in texts]


def test_file_validation_and_path_traversal_protection(tmp_path: Path) -> None:
    ext, mime = validate_upload_file(
        filename="manual.md",
        content_type="text/markdown",
        content=b"# Manual\nUse carefully.",
    )
    assert ext == ".md"
    assert mime == "text/markdown"

    with pytest.raises(BadRequestError):
        validate_upload_file(
            filename="../secret.txt",
            content_type="text/plain",
            content=b"hi",
        )

    with pytest.raises(BadRequestError):
        validate_upload_file(
            filename="script.exe",
            content_type="application/octet-stream",
            content=b"MZ",
        )

    with pytest.raises(BadRequestError):
        validate_upload_file(
            filename="big.txt",
            content_type="text/plain",
            content=b"a" * 50,
            max_file_size_bytes=10,
        )

    with pytest.raises(BadRequestError):
        validate_upload_file(
            filename="fake.pdf",
            content_type="application/pdf",
            content=b"NOT_A_PDF",
        )

    storage = LocalDocumentStorage(tmp_path)
    with pytest.raises(BadRequestError):
        storage._safe_resolve("../../etc/passwd")


def test_extraction_normalization_and_heading_chunking() -> None:
    html_bytes = (
        b"<html><head><script>alert(1)</script></head>"
        b"<body><h1>Care Guide</h1><p>Wipe gently.   Keep dry.</p></body></html>"
    )
    extracted = extract_document_text(content=html_bytes, extension=".html")
    assert "alert(1)" not in extracted.text
    assert "Care Guide" in extracted.headings
    assert normalize_text("a\r\n\r\n\r\nb   c") == "a\n\nb c"

    with pytest.raises(BadRequestError):
        extract_document_text(content=b"   \n  ", extension=".txt")

    md = (
        "# Warranty\n"
        + ("This product includes a two-year limited warranty. " * 6)
        + "\n\n# Care\nKeep away from moisture."
    )
    chunks = chunk_document_text(
        document_id=uuid.uuid4(),
        document_version=1,
        text=md,
        config=ChunkingConfig(max_chunk_chars=180, overlap_chars=40),
    )
    assert len(chunks) >= 3
    assert chunks[0].heading == "Warranty"
    assert chunks[-1].heading == "Care"
    assert chunks[0].token_count > 0


async def test_embedding_batching_and_dimension_mismatch() -> None:
    svc = EmbeddingService(
        DeterministicFakeEmbeddingProvider(dimension=384),
        expected_dimension=384,
        batch_size=2,
    )
    vecs = await svc.embed_batch(["hello", "world", "third"])
    assert len(vecs) == 3
    assert all(len(v) == 384 for v in vecs)

    with pytest.raises(BadRequestError):
        await svc.embed_batch(["valid", "   "])

    bad_svc = EmbeddingService(_WrongDimProvider(), expected_dimension=384)
    with pytest.raises(BadRequestError):
        await bad_svc.embed_batch(["hello"])


async def test_ingestion_idempotency_versioning_and_failure_preservation(
    tmp_path: Path,
) -> None:
    session = _FakeAsyncSession()
    storage = LocalDocumentStorage(tmp_path)
    embeddings = EmbeddingService(DeterministicFakeEmbeddingProvider(dimension=384))
    service = KnowledgeIngestionService(
        session=session,  # type: ignore[arg-type]
        storage=storage,
        embeddings=embeddings,
        chunking_config=ChunkingConfig(max_chunk_chars=200, overlap_chars=30),
    )
    repo = _InMemoryKnowledgeRepo()
    service._repo = repo  # type: ignore[assignment]

    actor_id = uuid.uuid4()
    product_id = uuid.uuid4()
    registered = await service.register_document(
        payload=KnowledgeDocumentCreate(
            title="Return Policy",
            document_type="return_policy",
            source_owner="support-ops",
            product_id=product_id,
            is_published=True,
            access_scope=KnowledgeAccessScope.PUBLIC,
        ),
        filename="return_policy.md",
        content_type="text/markdown",
        content=b"# Return Window\nItems may be returned within 30 days.",
        actor_id=actor_id,
    )
    assert registered.processing_status == KnowledgeDocumentStatus.UPLOADED

    indexed = await service.ingest_document(registered.id)
    assert indexed.processing_status == KnowledgeDocumentStatus.INDEXED
    assert indexed.active_version == 1
    chunk_count_v1 = len(repo.chunks)
    assert chunk_count_v1 >= 1

    # Idempotent re-run does not duplicate chunks
    again = await service.ingest_document(registered.id)
    assert again.active_version == 1
    assert len(repo.chunks) == chunk_count_v1

    # Simulate failed reprocessing of v2 -> v1 active_version & chunks remain intact!
    doc_record = repo.docs[registered.id]
    doc_record.storage_ref = "missing/file.md"
    with pytest.raises(NotFoundError):
        await service.reprocess_document(registered.id, actor_id=actor_id)

    failed = await service.get_document(registered.id)
    assert failed.processing_status == KnowledgeDocumentStatus.FAILED
    assert failed.active_version == 1
    assert len(repo.chunks) == chunk_count_v1

    # Archive and delete
    archived = await service.archive_document(registered.id, actor_id=actor_id)
    assert archived.processing_status == KnowledgeDocumentStatus.ARCHIVED
    assert archived.is_published is False
    await service.delete_document(registered.id, actor_id=actor_id)
    assert registered.id not in repo.docs


def test_celery_task_does_not_retry_permanent_validation_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fail_permanent(**kwargs: Any) -> str:
        del kwargs
        raise BadRequestError("Malformed document")

    monkeypatch.setattr(
        "app.ai.rag.tasks.run_document_ingestion_job",
        _fail_permanent,
    )
    with pytest.raises(BadRequestError):
        ingest_document_task.run(str(uuid.uuid4()))
