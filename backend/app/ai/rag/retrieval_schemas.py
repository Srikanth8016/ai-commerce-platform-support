"""Pydantic v2 schemas for Phase 8.2 RAG retrieval, fusion, reranking, and context."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.rag.models import KnowledgeAccessScope

RetrievalStrategy = Literal["semantic", "keyword", "hybrid"]


class RetrievalFilter(BaseModel):
    """Server-enforced metadata and authorization filters for RAG retrieval."""

    document_id: uuid.UUID | None = None
    document_type: str | None = Field(default=None, max_length=64)
    product_id: uuid.UUID | None = None
    access_scope: KnowledgeAccessScope = KnowledgeAccessScope.PUBLIC
    published_only: bool = True


class RetrievalCandidate(BaseModel):
    """Single candidate chunk with separate retrieval and reranking scores."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    document_type: str
    document_version: int
    chunk_index: int
    heading: str | None = None
    content: str
    product_id: uuid.UUID | None = None
    retrieval_method: Literal["semantic", "keyword", "hybrid"]
    semantic_score: float | None = None
    keyword_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    retrieval_rank: int = Field(ge=1)
    source_ref: str


class EvidenceItem(BaseModel):
    """Structured, source-attributed evidence block returned to AI agents."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    document_version: int
    heading: str | None = None
    text: str
    source_type: str
    product_id: uuid.UUID | None = None
    retrieval_method: Literal["semantic", "keyword", "hybrid"]
    retrieval_rank: int = Field(ge=1)
    rerank_score: float | None = None
    source_ref: str


class RetrievalResponse(BaseModel):
    """Complete RAG retrieval outcome with evidence, citations, and telemetry."""

    execution_id: str
    query: str
    normalized_query: str
    strategy: RetrievalStrategy
    evidence: list[EvidenceItem] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    insufficient_evidence: bool = False
    cache_hit: bool = False
    reranker_used: str = "none"
    semantic_count: int = 0
    keyword_count: int = 0
    duration_ms: float = 0.0


class KnowledgeSearchAPIRequest(BaseModel):
    """Authenticated API payload for POST /api/v1/knowledge/search."""

    query: str = Field(min_length=2, max_length=1000)
    product_id: uuid.UUID | None = None
    document_type: str | None = Field(default=None, max_length=64)
    top_k: int = Field(default=5, ge=1, le=20)
    strategy: RetrievalStrategy = "hybrid"
    include_internal: bool = False
