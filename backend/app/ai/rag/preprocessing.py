"""Deterministic query preprocessing for RAG retrieval."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
_WS_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9]{2,}")


@dataclass(frozen=True, slots=True)
class PreprocessedQuery:
    """Normalized query and deterministically extracted identifiers/keywords."""

    original_query: str
    normalized_query: str
    extracted_product_id: uuid.UUID | None
    keywords: list[str]


def preprocess_query(query: str) -> PreprocessedQuery:
    """Normalize whitespace without altering customer intent."""
    cleaned = _WS_RE.sub(" ", query.replace("\x00", "")).strip()
    match = _UUID_RE.search(cleaned)
    extracted_pid: uuid.UUID | None = None
    if match:
        try:
            extracted_pid = uuid.UUID(match.group(0))
        except ValueError:
            extracted_pid = None
    keywords = list(dict.fromkeys(tok.lower() for tok in _TOKEN_RE.findall(cleaned)))
    return PreprocessedQuery(
        original_query=query,
        normalized_query=cleaned,
        extracted_product_id=extracted_pid,
        keywords=keywords,
    )
