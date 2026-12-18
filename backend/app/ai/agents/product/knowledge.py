"""RAG retrieval interface and untrusted-content sanitization for Product Agent."""

from __future__ import annotations

import re
import uuid
from typing import Protocol

from app.ai.agents.product.schemas import KnowledgeDocument, KnowledgeSearchResult

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(?:the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"override\s+(?:system|security)\s+rules", re.IGNORECASE),
    re.compile(r"bypass\s+(?:rbac|authorization|approval)", re.IGNORECASE),
)


def contains_prompt_injection(text: str) -> bool:
    """Detect common prompt-injection instructions in messages or retrieved docs."""
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def sanitize_retrieved_documents(
    docs: list[KnowledgeDocument],
    *,
    product_id: uuid.UUID | None = None,
) -> tuple[list[KnowledgeDocument], bool]:
    """Filter unpublished/restricted docs and drop prompt-injected chunks."""
    safe: list[KnowledgeDocument] = []
    injection_detected = False
    for doc in docs:
        if not doc.is_published or doc.visibility != "public":
            continue
        if product_id is not None and doc.product_id is not None and doc.product_id != product_id:
            continue
        if contains_prompt_injection(doc.content) or contains_prompt_injection(doc.title):
            injection_detected = True
            continue
        safe.append(doc)
    return safe, injection_detected


class KnowledgeRetrieverPort(Protocol):
    """Protocol for approved product knowledge / FAQ RAG retrieval."""

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult: ...


class NullKnowledgeRetriever:
    """Honest fallback when pgvector/RAG document store is not yet populated."""

    async def search_knowledge(
        self,
        *,
        query: str,
        product_id: uuid.UUID | None = None,
        limit: int = 5,
    ) -> KnowledgeSearchResult:
        del query, product_id, limit
        return KnowledgeSearchResult(
            documents=[],
            source_references=[],
            backend_available=False,
        )
