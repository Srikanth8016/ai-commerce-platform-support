"""Isolated unit tests for Phase 8.2 Production RAG Retrieval Engine."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from redis.exceptions import RedisError

from app.ai.embeddings.service import (
    DeterministicFakeEmbeddingProvider,
    EmbeddingService,
)
from app.ai.rag.cache import RetrievalCache
from app.ai.rag.context import ContextAssembler
from app.ai.rag.fusion import ReciprocalRankFusion
from app.ai.rag.models import (
    KnowledgeAccessScope,
    KnowledgeChunkRecord,
    KnowledgeDocumentRecord,
    KnowledgeDocumentStatus,
)
from app.ai.rag.preprocessing import preprocess_query
from app.ai.rag.reranker import LexicalOverlapReranker
from app.ai.rag.retrieval import (
    RagRetrievalKnowledgeAdapter,
    RagRetrievalService,
)
from app.ai.rag.retrieval_schemas import RetrievalCandidate, RetrievalFilter
from app.core.exceptions import BadRequestError, ServiceUnavailableError


def _make_record(
    *,
    doc_id: uuid.UUID | None = None,
    title: str = "Studio Pro Care Guide",
    doc_type: str = "product_manual",
    version: int = 1,
    active_version: int = 1,
    chunk_idx: int = 0,
    content: str = "Wipe ear cushions gently with a dry microfiber cloth.",
    heading: str | None = "Care Instructions",
    product_id: uuid.UUID | None = None,
    is_published: bool = True,
    access_scope: str = KnowledgeAccessScope.PUBLIC.value,
    status: str = KnowledgeDocumentStatus.INDEXED.value,
) -> tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord]:
    did = doc_id or uuid.uuid4()
    now = datetime.now(UTC)
    doc = KnowledgeDocumentRecord(
        id=did,
        title=title,
        original_filename="guide.md",
        document_type=doc_type,
        mime_type="text/markdown",
        file_size=128,
        storage_ref="doc/v1.md",
        source_owner="support-ops",
        product_id=product_id,
        version=version,
        active_version=active_version,
        is_published=is_published,
        access_scope=access_scope,
        processing_status=status,
        created_at=now,
        updated_at=now,
    )
    chunk = KnowledgeChunkRecord(
        id=uuid.uuid4(),
        document_id=did,
        document_version=version,
        chunk_index=chunk_idx,
        content=content,
        heading=heading,
        token_count=len(content.split()),
        char_count=len(content),
        product_id=product_id,
        is_published=is_published,
        access_scope=access_scope,
        embedding_model="fake-minilm-384",
        embedding_dimension=384,
        embedding=[0.0] * 384,
        metadata_json={},
    )
    return chunk, doc


class _FakeRetrievalRepo:
    def __init__(self) -> None:
        self.items: list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]] = []
        self.fail_db = False

    def _matches(
        self,
        chunk: KnowledgeChunkRecord,
        doc: KnowledgeDocumentRecord,
        *,
        product_id: uuid.UUID | None,
        document_id: uuid.UUID | None,
        document_type: str | None,
        access_scope: KnowledgeAccessScope,
        published_only: bool,
    ) -> bool:
        if doc.processing_status != KnowledgeDocumentStatus.INDEXED.value:
            return False
        if doc.active_version != chunk.document_version:
            return False
        if chunk.access_scope != access_scope.value:
            return False
        if published_only and (not chunk.is_published or not doc.is_published):
            return False
        if product_id is not None and chunk.product_id != product_id:
            return False
        if document_id is not None and chunk.document_id != document_id:
            return False
        return not (document_type is not None and doc.document_type != document_type)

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
        del query_vector, embedding_model
        if self.fail_db:
            raise ServiceUnavailableError("Database connection lost.")
        matched = [
            (c, d, score)
            for c, d, score in self.items
            if self._matches(
                c,
                d,
                product_id=product_id,
                document_id=document_id,
                document_type=document_type,
                access_scope=access_scope,
                published_only=published_only,
            )
        ]
        matched.sort(key=lambda r: r[2], reverse=True)
        return matched[:limit]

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
        if self.fail_db:
            raise ServiceUnavailableError("Database connection lost.")
        q_terms = {w.lower() for w in query.split() if len(w) > 2}
        results: list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]] = []
        for c, d, _ in self.items:
            if not self._matches(
                c,
                d,
                product_id=product_id,
                document_id=document_id,
                document_type=document_type,
                access_scope=access_scope,
                published_only=published_only,
            ):
                continue
            overlap = sum(1 for t in q_terms if t in c.content.lower())
            if overlap > 0:
                results.append((c, d, float(overlap)))
        results.sort(key=lambda r: r[2], reverse=True)
        return results[:limit]


class _FakeRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.store: dict[str, str] = {}
        self.fail = fail

    async def get(self, key: str) -> str | None:
        if self.fail:
            raise RedisError("Redis unavailable")
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        del ex
        if self.fail:
            raise RedisError("Redis unavailable")
        self.store[key] = value

    async def incr(self, key: str) -> int:
        if self.fail:
            raise RedisError("Redis unavailable")
        val = int(self.store.get(key, "0")) + 1
        self.store[key] = str(val)
        return val


def test_query_preprocessing_and_rrf_deduplication() -> None:
    pid = uuid.uuid4()
    prep = preprocess_query(f"  Care   instructions for  {pid}  ")
    assert prep.normalized_query == f"Care instructions for {pid}"
    assert prep.extracted_product_id == pid

    cid = uuid.uuid4()
    did = uuid.uuid4()
    c1 = RetrievalCandidate(
        chunk_id=cid,
        document_id=did,
        document_title="Manual",
        document_type="product_manual",
        document_version=1,
        chunk_index=0,
        content="Care instructions",
        retrieval_method="semantic",
        semantic_score=0.88,
        retrieval_rank=1,
        source_ref=f"kb:{did}:v1#c0",
    )
    c2 = c1.model_copy(
        update={
            "retrieval_method": "keyword",
            "semantic_score": None,
            "keyword_score": 2.0,
        }
    )
    fused = ReciprocalRankFusion().fuse(
        semantic_candidates=[c1],
        keyword_candidates=[c2],
        limit=5,
    )
    assert len(fused) == 1
    assert fused[0].retrieval_method == "hybrid"
    assert fused[0].semantic_score == 0.88
    assert fused[0].keyword_score == 2.0
    assert fused[0].rrf_score is not None


async def test_hybrid_retrieval_filtering_threshold_and_access_scope() -> None:
    repo = _FakeRetrievalRepo()
    pid = uuid.uuid4()
    other_pid = uuid.uuid4()

    c_pub, d_pub = _make_record(
        product_id=pid,
        content="Wipe Studio Pro ear cushions with a dry microfiber cloth.",
    )
    c_low, d_low = _make_record(
        product_id=pid,
        content="Unrelated low similarity chunk.",
    )
    c_internal, d_internal = _make_record(
        product_id=pid,
        access_scope=KnowledgeAccessScope.INTERNAL.value,
        content="Internal escalation playbook for microfiber warranty.",
    )
    c_unpub, d_unpub = _make_record(
        product_id=pid,
        is_published=False,
        content="Draft unpublished microfiber note.",
    )
    c_obsolete, d_obsolete = _make_record(
        product_id=pid,
        version=1,
        active_version=2,
        content="Obsolete v1 microfiber note.",
    )
    c_other_prod, d_other_prod = _make_record(
        product_id=other_pid,
        content="Other product microfiber note.",
    )

    repo.items = [
        (c_pub, d_pub, 0.85),
        (c_low, d_low, 0.10),
        (c_internal, d_internal, 0.95),
        (c_unpub, d_unpub, 0.92),
        (c_obsolete, d_obsolete, 0.91),
        (c_other_prod, d_other_prod, 0.90),
    ]

    embeddings = EmbeddingService(DeterministicFakeEmbeddingProvider(dimension=384))
    service = RagRetrievalService(
        repository=repo,
        embeddings=embeddings,
        similarity_threshold=0.25,
    )

    res = await service.retrieve(
        query="microfiber cloth care",
        filters=RetrievalFilter(
            product_id=pid,
            access_scope=KnowledgeAccessScope.PUBLIC,
            published_only=True,
        ),
        strategy="hybrid",
        top_k=5,
    )
    assert not res.insufficient_evidence
    assert len(res.evidence) == 1
    assert res.evidence[0].chunk_id == c_pub.id
    assert res.source_references == [f"kb:{d_pub.id}:v1#c0"]
    assert res.reranker_used == "lexical_overlap_fallback"

    empty_res = await service.retrieve(
        query="nonexistent quantum charger",
        filters=RetrievalFilter(product_id=uuid.uuid4()),
        strategy="semantic",
    )
    assert empty_res.insufficient_evidence is True
    assert empty_res.evidence == []


async def test_reranker_context_budget_and_cache_isolation() -> None:
    repo = _FakeRetrievalRepo()
    pid = uuid.uuid4()
    c1, d1 = _make_record(
        product_id=pid,
        content="A" * 180 + " warranty details",
        heading="Warranty",
    )
    c2, d2 = _make_record(
        product_id=pid,
        content="B" * 180 + " warranty coverage",
        heading="Coverage",
    )
    repo.items = [(c1, d1, 0.80), (c2, d2, 0.78)]

    fake_redis = _FakeRedis()
    cache = RetrievalCache(redis_client=fake_redis, ttl_seconds=60)
    embeddings = EmbeddingService(DeterministicFakeEmbeddingProvider(dimension=384))
    service = RagRetrievalService(
        repository=repo,
        embeddings=embeddings,
        reranker=LexicalOverlapReranker(),
        context_assembler=ContextAssembler(max_context_chars=250, max_items=5),
        cache=cache,
    )

    first = await service.retrieve(
        query="warranty",
        filters=RetrievalFilter(product_id=pid, access_scope=KnowledgeAccessScope.PUBLIC),
    )
    assert first.cache_hit is False
    # Second chunk would push total > 250 chars, so ContextAssembler stops cleanly at 1 item
    assert len(first.evidence) == 1

    second = await service.retrieve(
        query="warranty",
        filters=RetrievalFilter(product_id=pid, access_scope=KnowledgeAccessScope.PUBLIC),
    )
    assert second.cache_hit is True

    # Different access scope must not hit PUBLIC cache
    internal_miss = await service.retrieve(
        query="warranty",
        filters=RetrievalFilter(product_id=pid, access_scope=KnowledgeAccessScope.INTERNAL),
    )
    assert internal_miss.cache_hit is False

    # Epoch invalidation forces fresh retrieval
    await cache.invalidate_all()
    after_inv = await service.retrieve(
        query="warranty",
        filters=RetrievalFilter(product_id=pid, access_scope=KnowledgeAccessScope.PUBLIC),
    )
    assert after_inv.cache_hit is False

    # Redis unavailable degrades gracefully
    down_cache = RetrievalCache(redis_client=_FakeRedis(fail=True))
    down_svc = RagRetrievalService(
        repository=repo,
        embeddings=embeddings,
        cache=down_cache,
    )
    degraded = await down_svc.retrieve(query="warranty", filters=RetrievalFilter(product_id=pid))
    assert degraded.cache_hit is False
    assert len(degraded.evidence) == 2


async def test_dimension_mismatch_db_failure_and_product_adapter() -> None:
    repo = _FakeRetrievalRepo()
    pid = uuid.uuid4()
    c1, d1 = _make_record(product_id=pid, content="Battery lasts 30 hours.")
    repo.items = [(c1, d1, 0.90)]

    with pytest.raises(BadRequestError):
        EmbeddingService(
            DeterministicFakeEmbeddingProvider(dimension=128),
            expected_dimension=384,
        )

    embeddings = EmbeddingService(DeterministicFakeEmbeddingProvider(dimension=384))
    service = RagRetrievalService(repository=repo, embeddings=embeddings)

    adapter = RagRetrievalKnowledgeAdapter(service)
    adapted = await adapter.search_knowledge(query="battery hours", product_id=pid)
    assert adapted.backend_available is True
    assert len(adapted.documents) == 1
    assert adapted.source_references == [f"kb:{d1.id}:v1#c0"]

    repo.fail_db = True
    with pytest.raises(ServiceUnavailableError):
        await service.retrieve(query="battery hours")
