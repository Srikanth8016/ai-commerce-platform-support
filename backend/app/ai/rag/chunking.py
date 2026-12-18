"""Heading-, paragraph-, and sentence-aware chunking with metadata."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from app.ai.rag.schemas import TextChunk

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    """Configurable chunking bounds."""

    max_chunk_chars: int = 800
    overlap_chars: int = 120


def _split_oversized_paragraph(paragraph: str, max_chars: int) -> list[str]:
    if len(paragraph) <= max_chars:
        return [paragraph]
    sentences = _SENTENCE_SPLIT_RE.split(paragraph)
    pieces: list[str] = []
    buf = ""
    for sent in sentences:
        if len(sent) > max_chars:
            if buf:
                pieces.append(buf.strip())
                buf = ""
            for i in range(0, len(sent), max_chars):
                pieces.append(sent[i : i + max_chars].strip())
        elif len(buf) + len(sent) + 1 <= max_chars:
            buf = f"{buf} {sent}".strip()
        else:
            if buf:
                pieces.append(buf.strip())
            buf = sent
    if buf:
        pieces.append(buf.strip())
    return [p for p in pieces if p]


def chunk_document_text(
    *,
    document_id: uuid.UUID,
    document_version: int,
    text: str,
    config: ChunkingConfig | None = None,
    base_metadata: dict[str, Any] | None = None,
) -> list[TextChunk]:
    """Split normalized text into heading-aware, overlapping TextChunk records."""
    cfg = config or ChunkingConfig()
    max_chars = max(100, cfg.max_chunk_chars)
    overlap = max(0, min(cfg.overlap_chars, max_chars // 2))

    sections: list[tuple[str | None, str]] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if current_lines:
                sections.append((current_heading, "\n".join(current_lines).strip()))
                current_lines = []
            current_heading = stripped.lstrip("#").strip() or None
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_heading, "\n".join(current_lines).strip()))

    chunks: list[TextChunk] = []
    chunk_idx = 0
    for heading, body in sections:
        if not body:
            continue
        paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
        expanded: list[str] = []
        for para in paragraphs:
            expanded.extend(_split_oversized_paragraph(para, max_chars))

        current_buf = ""
        for unit in expanded:
            candidate = f"{current_buf}\n\n{unit}".strip() if current_buf else unit
            if len(candidate) <= max_chars:
                current_buf = candidate
            else:
                if current_buf:
                    chunks.append(
                        _build_chunk(
                            document_id=document_id,
                            document_version=document_version,
                            chunk_index=chunk_idx,
                            content=current_buf,
                            heading=heading,
                            base_metadata=base_metadata,
                        )
                    )
                    chunk_idx += 1
                    tail = current_buf[-overlap:] if overlap > 0 else ""
                    current_buf = f"{tail} {unit}".strip() if tail else unit
                    if len(current_buf) > max_chars:
                        current_buf = unit[:max_chars]
                else:
                    current_buf = unit[:max_chars]
        if current_buf:
            chunks.append(
                _build_chunk(
                    document_id=document_id,
                    document_version=document_version,
                    chunk_index=chunk_idx,
                    content=current_buf,
                    heading=heading,
                    base_metadata=base_metadata,
                )
            )
            chunk_idx += 1

    return chunks


def _build_chunk(
    *,
    document_id: uuid.UUID,
    document_version: int,
    chunk_index: int,
    content: str,
    heading: str | None,
    base_metadata: dict[str, Any] | None,
) -> TextChunk:
    meta = dict(base_metadata or {})
    if heading:
        meta["heading"] = heading
    return TextChunk(
        chunk_id=uuid.uuid4(),
        document_id=document_id,
        document_version=document_version,
        chunk_index=chunk_index,
        content=content,
        heading=heading,
        char_count=len(content),
        token_count=len(content.split()),
        metadata=meta,
    )
