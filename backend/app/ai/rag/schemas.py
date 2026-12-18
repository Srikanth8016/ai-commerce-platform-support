"""Pydantic v2 schemas for RAG document lifecycle, chunking, and admin APIs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.rag.models import KnowledgeAccessScope, KnowledgeDocumentStatus


class KnowledgeDocumentCreate(BaseModel):
    """Metadata payload for registering a knowledge document."""

    title: str = Field(min_length=1, max_length=255)
    document_type: str = Field(min_length=1, max_length=64)
    source_owner: str = Field(min_length=1, max_length=120)
    product_id: uuid.UUID | None = None
    is_published: bool = False
    access_scope: KnowledgeAccessScope = KnowledgeAccessScope.PUBLIC


class KnowledgeDocumentResponse(BaseModel):
    """Admin-safe serialized knowledge document record (excludes internal storage_ref)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    original_filename: str
    document_type: str
    mime_type: str
    file_size: int
    source_owner: str
    product_id: uuid.UUID | None
    version: int
    active_version: int | None
    is_published: bool
    access_scope: KnowledgeAccessScope
    processing_status: KnowledgeDocumentStatus
    error_category: str | None
    error_message: str | None
    embedding_model: str | None
    embedding_dimension: int | None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    """Paginated list of knowledge documents."""

    items: list[KnowledgeDocumentResponse]
    total: int
    limit: int
    offset: int


class TextChunk(BaseModel):
    """Chunked document unit with preserved heading and provenance metadata."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_version: int
    chunk_index: int
    content: str
    heading: str | None = None
    char_count: int
    token_count: int
    metadata: dict[str, Any] = Field(default_factory=dict)
