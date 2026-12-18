"""Production RAG retrieval engine combining semantic, keyword, RRF, rerank, and cache."""

from __future__ import annotations

import time
import uuid
from typing import Protocol

from app.ai.agents.product.schemas import KnowledgeDocument, KnowledgeSearchResult
from app.ai.embeddings.service import EmbeddingService
from app.ai.rag.cache import RetrievalCache
from app.ai.rag.context import ContextAssembler
from app.ai.rag.fusion import ReciprocalRankFusion
from app.ai.rag.models import KnowledgeAccessScope, KnowledgeChunkRecord, KnowledgeDocumentRecord
from app.ai.rag.preprocessing import preprocess_query
from app.ai.rag.reranker import LexicalOverlapReranker, RerankerPort
from app.ai.rag.retrieval_schemas import (
    RetrievalCandidate,
    RetrievalFilter,
    RetrievalResponse,
    RetrievalStrategy,
)
from app.core.logging import get_logger

logger = get_logger("app.ai.rag.retrieval")


class RetrievalRepositoryPort(Protocol):
    """Repository interface for semantic and keyword chunk retrieval."""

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
    ) -> list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]]: ...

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
    ) -> list[tuple[KnowledgeChunkRecord, KnowledgeDocumentRecord, float]]: ...


def _to_candidate(
    *,
    chunk: KnowledgeChunkRecord,
    doc: KnowledgeDocumentRecord,
    method: str,
    rank: int,
    semantic_score: float | None = None,
    keyword_score: float | None = None,
) -> RetrievalCandidate:
    return RetrievalCandidate(
        chunk_id=chunk.id,
        document_id=doc.id,
        document_title=doc.title,
        document_type=doc.document_type,
        document_version=chunk.document_version,
        chunk_index=chunk.chunk_index,
        heading=chunk.heading,
        content=chunk.content,
        product_id=doc.product_id,
        retrieval_method=method,  # type: ignore[arg-type]
        semantic_score=semantic_score,
        keyword_score=keyword_score,
        retrieval_rank=rank,
        source_ref=f"kb:{doc.id}:v{chunk.document_version}#c{chunk.chunk_index}",
    )


class RagRetrievalService:
    """Orchestrates query preprocessing, hybrid search, reranking, and context assembly."""

    def __init__(
        self,
        *,
        repository: RetrievalRepositoryPort,
        embeddings: EmbeddingService,
        fusion: ReciprocalRankFusion | None = None,
        reranker: RerankerPort | None = None,
        context_assembler: ContextAssembler | None = None,
        cache: RetrievalCache | None = None,
        similarity_threshold: float = 0.25,
    ) -> None:
        self._repo = repository
        self._embeddings = embeddings
        self._fusion = fusion or ReciprocalRankFusion()
        self._reranker: RerankerPort = reranker or LexicalOverlapReranker()
        self._context = context_assembler or ContextAssembler()
        self._cache = cache or RetrievalCache()
        self._similarity_threshold = similarity_threshold

    async def retrieve(
        self,
        *,
        query: str,
        filters: RetrievalFilter | None = None,
        strategy: RetrievalStrategy = "hybrid",
        top_k: int = 5,
        candidate_limit: int = 15,
    ) -> RetrievalResponse:
        started = time.perf_counter()
        exec_id = f"ret-{uuid.uuid4().hex[:10]}"
        active_filters = filters or RetrievalFilter()
        prep = preprocess_query(query)
        effective_filters = (
            active_filters.model_copy(update={"product_id": prep.extracted_product_id})
            if active_filters.product_id is None and prep.extracted_product_id is not None
            else active_filters
        )

        cached = await self._cache.get(
            normalized_query=prep.normalized_query,
            strategy=strategy,
            filters=effective_filters,
            embedding_model=self._embeddings.model_name,
            top_k=top_k,
        )
        if cached is not None:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "rag.retrieval_completed",
                execution_id=exec_id,
                strategy=strategy,
                cache_hit=True,
                duration_ms=duration_ms,
                evidence_count=len(cached.evidence),
            )
            return cached.model_copy(
                update={
                    "execution_id": exec_id,
                    "cache_hit": True,
                    "duration_ms": duration_ms,
                }
            )

        semantic_cands: list[RetrievalCandidate] = []
        keyword_cands: list[RetrievalCandidate] = []

        if strategy in ("semantic", "hybrid"):
            vectors = await self._embeddings.embed_batch([prep.normalized_query])
            if vectors:
                sem_rows = await self._repo.search_similar_chunks(
                    query_vector=vectors[0],
                    embedding_model=self._embeddings.model_name,
                    product_id=effective_filters.product_id,
                    document_id=effective_filters.document_id,
                    document_type=effective_filters.document_type,
                    access_scope=effective_filters.access_scope,
                    published_only=effective_filters.published_only,
                    limit=candidate_limit,
                )
                filtered_sem = [
                    (chunk, doc, sim)
                    for chunk, doc, sim in sem_rows
                    if sim >= self._similarity_threshold
                ]
                semantic_cands = [
                    _to_candidate(
                        chunk=chunk,
                        doc=doc,
                        method="semantic",
                        rank=idx,
                        semantic_score=round(sim, 6),
                    )
                    for idx, (chunk, doc, sim) in enumerate(filtered_sem, start=1)
                ]

        if strategy in ("keyword", "hybrid"):
            kw_rows = await self._repo.search_keyword_chunks(
                query=prep.normalized_query,
                product_id=effective_filters.product_id,
                document_id=effective_filters.document_id,
                document_type=effective_filters.document_type,
                access_scope=effective_filters.access_scope,
                published_only=effective_filters.published_only,
                limit=candidate_limit,
            )
            keyword_cands = [
                _to_candidate(
                    chunk=chunk,
                    doc=doc,
                    method="keyword",
                    rank=idx,
                    keyword_score=round(score, 6),
                )
                for idx, (chunk, doc, score) in enumerate(kw_rows, start=1)
            ]

        if strategy == "semantic":
            merged = semantic_cands[:candidate_limit]
        elif strategy == "keyword":
            merged = keyword_cands[:candidate_limit]
        else:
            merged = self._fusion.fuse(
                semantic_candidates=semantic_cands,
                keyword_candidates=keyword_cands,
                limit=candidate_limit,
            )

        reranked = await self._reranker.rerank(
            query=prep.normalized_query,
            candidates=merged,
            top_k=top_k,
        )
        evidence, refs = self._context.assemble(reranked)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)

        response = RetrievalResponse(
            execution_id=exec_id,
            query=query,
            normalized_query=prep.normalized_query,
            strategy=strategy,
            evidence=evidence,
            source_references=refs,
            insufficient_evidence=len(evidence) == 0,
            cache_hit=False,
            reranker_used=self._reranker.name if reranked else "none",
            semantic_count=len(semantic_cands),
            keyword_count=len(keyword_cands),
            duration_ms=duration_ms,
        )
        await self._cache.set(
            normalized_query=prep.normalized_query,
            strategy=strategy,
            filters=effective_filters,
            embedding_model=self._embeddings.model_name,
            top_k=top_k,
            response=response,
        )
        logger.info(
            "rag.retrieval_completed",
            execution_id=exec_id,
            strategy=strategy,
            cache_hit=False,
            semantic_count=len(semantic_cands),
            keyword_count=len(keyword_cands),
            reranker=response.reranker_used,
            evidence_count=len(evidence),
            duration_ms=duration_ms,
        )
        return response


class RagRetrievalKnowledgeAdapter:
    """Bridges Phase 8.2 RagRetrievalService to ProductAgent's KnowledgeRetrieverPort."""

    def __init__(self, retrieval_service: RagRetrievalService) -> None:
        self._retrieval = retrieval_service

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult:
        res = await self._retrieval.retrieve(
            query=query,
            filters=RetrievalFilter(
                product_id=product_id,
                access_scope=KnowledgeAccessScope.PUBLIC,
                published_only=True,
            ),
            strategy="hybrid",
            top_k=limit,
        )
        docs = [
            KnowledgeDocument(
                doc_id=str(item.document_id),
                title=item.document_title,
                content=item.text,
                source_ref=item.source_ref,
                product_id=item.product_id,
                is_published=True,
                visibility=KnowledgeAccessScope.PUBLIC.value,
                score=item.rerank_score or 0.0,
            )
            for item in res.evidence
        ]
        return KnowledgeSearchResult(
            documents=docs,
            source_references=res.source_references,
            backend_available=True,
        )
