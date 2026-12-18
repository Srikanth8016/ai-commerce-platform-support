"""Reciprocal Rank Fusion (RRF) for hybrid semantic + keyword retrieval."""

from __future__ import annotations

import uuid

from app.ai.rag.retrieval_schemas import RetrievalCandidate


class ReciprocalRankFusion:
    """Merges and deduplicates semantic and keyword candidates using weighted RRF."""

    def __init__(
        self,
        *,
        k: int = 60,
        semantic_weight: float = 0.6,
        keyword_weight: float = 0.4,
    ) -> None:
        self._k = max(1, k)
        self._semantic_weight = semantic_weight
        self._keyword_weight = keyword_weight

    def fuse(
        self,
        *,
        semantic_candidates: list[RetrievalCandidate],
        keyword_candidates: list[RetrievalCandidate],
        limit: int = 20,
    ) -> list[RetrievalCandidate]:
        merged: dict[uuid.UUID, RetrievalCandidate] = {}
        scores: dict[uuid.UUID, float] = {}

        for rank, cand in enumerate(semantic_candidates, start=1):
            rrf = self._semantic_weight / (self._k + rank)
            scores[cand.chunk_id] = scores.get(cand.chunk_id, 0.0) + rrf
            merged[cand.chunk_id] = cand.model_copy(
                update={"retrieval_method": "semantic"}
            )

        for rank, cand in enumerate(keyword_candidates, start=1):
            rrf = self._keyword_weight / (self._k + rank)
            scores[cand.chunk_id] = scores.get(cand.chunk_id, 0.0) + rrf
            existing = merged.get(cand.chunk_id)
            if existing is not None:
                merged[cand.chunk_id] = existing.model_copy(
                    update={
                        "retrieval_method": "hybrid",
                        "keyword_score": cand.keyword_score,
                    }
                )
            else:
                merged[cand.chunk_id] = cand.model_copy(
                    update={"retrieval_method": "keyword"}
                )

        ordered = sorted(
            merged.values(),
            key=lambda c: scores[c.chunk_id],
            reverse=True,
        )[:limit]

        return [
            cand.model_copy(
                update={
                    "rrf_score": round(scores[cand.chunk_id], 6),
                    "retrieval_rank": idx,
                }
            )
            for idx, cand in enumerate(ordered, start=1)
        ]
