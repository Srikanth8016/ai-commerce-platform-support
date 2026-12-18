"""Reranker interface and deterministic lexical-overlap fallback reranker."""

from __future__ import annotations

import re
from typing import Protocol

from app.ai.rag.retrieval_schemas import RetrievalCandidate

_WORD_RE = re.compile(r"[a-zA-Z0-9]{2,}")


class RerankerPort(Protocol):
    """Protocol for independent candidate reranking."""

    name: str

    async def rerank(
        self,
        *,
        query: str,
        candidates: list[RetrievalCandidate],
        top_k: int,
    ) -> list[RetrievalCandidate]: ...


class LexicalOverlapReranker:
    """Transparent deterministic fallback reranker when no cross-encoder is configured."""

    name: str = "lexical_overlap_fallback"

    async def rerank(
        self,
        *,
        query: str,
        candidates: list[RetrievalCandidate],
        top_k: int,
    ) -> list[RetrievalCandidate]:
        if not candidates:
            return []
        q_terms = {t.lower() for t in _WORD_RE.findall(query)}
        scored: list[tuple[float, int, RetrievalCandidate]] = []
        for idx, cand in enumerate(candidates):
            if not q_terms:
                overlap = 0.0
            else:
                doc_terms = {t.lower() for t in _WORD_RE.findall(cand.content)}
                heading_terms = (
                    {t.lower() for t in _WORD_RE.findall(cand.heading)}
                    if cand.heading
                    else set()
                )
                body_ratio = len(q_terms & doc_terms) / len(q_terms)
                heading_bonus = 0.25 if (q_terms & heading_terms) else 0.0
                base = cand.rrf_score or cand.semantic_score or cand.keyword_score or 0.0
                overlap = round(body_ratio + heading_bonus + (0.1 * base), 6)
            scored.append((overlap, idx, cand))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            cand.model_copy(
                update={
                    "rerank_score": score,
                    "retrieval_rank": rank,
                }
            )
            for rank, (score, _, cand) in enumerate(scored[:top_k], start=1)
        ]
