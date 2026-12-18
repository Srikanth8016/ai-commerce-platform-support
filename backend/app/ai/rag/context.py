"""Deterministic context assembly and source attribution for AI agents."""

from __future__ import annotations

import uuid

from app.ai.rag.retrieval_schemas import EvidenceItem, RetrievalCandidate


class ContextAssembler:
    """Deduplicates candidates, enforces context budget, and preserves source citations."""

    def __init__(
        self,
        *,
        max_context_chars: int = 4000,
        max_items: int = 6,
    ) -> None:
        self._max_context_chars = max(200, max_context_chars)
        self._max_items = max(1, max_items)

    def assemble(
        self, candidates: list[RetrievalCandidate]
    ) -> tuple[list[EvidenceItem], list[str]]:
        seen_chunks: set[uuid.UUID] = set()
        evidence: list[EvidenceItem] = []
        refs: list[str] = []
        used_chars = 0

        for cand in candidates:
            if cand.chunk_id in seen_chunks:
                continue
            if len(evidence) >= self._max_items:
                break

            text = cand.content.strip()
            if not text:
                continue

            if used_chars + len(text) > self._max_context_chars:
                # Never silently drop all evidence if first item exceeds budget;
                # otherwise stop cleanly at chunk boundary to avoid mid-sentence cuts.
                if not evidence:
                    text = text[: self._max_context_chars].rstrip()
                else:
                    break

            seen_chunks.add(cand.chunk_id)
            used_chars += len(text)
            evidence.append(
                EvidenceItem(
                    chunk_id=cand.chunk_id,
                    document_id=cand.document_id,
                    document_title=cand.document_title,
                    document_version=cand.document_version,
                    heading=cand.heading,
                    text=text,
                    source_type=cand.document_type,
                    product_id=cand.product_id,
                    retrieval_method=cand.retrieval_method,
                    retrieval_rank=cand.retrieval_rank,
                    rerank_score=cand.rerank_score,
                    source_ref=cand.source_ref,
                )
            )
            if cand.source_ref not in refs:
                refs.append(cand.source_ref)

        return evidence, refs
