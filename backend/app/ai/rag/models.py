"""SQLAlchemy ORM models for RAG knowledge documents and pgvector chunks."""

from __future__ import annotations

import uuid
from enum import StrEnum
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

DEFAULT_EMBEDDING_DIMENSION = 384


class KnowledgeDocumentStatus(StrEnum):
    """Lifecycle and ingestion statuses for knowledge documents."""

    UPLOADED = "uploaded"
    PENDING = "pending"
    PROCESSING = "processing"
    INDEXED = "indexed"
    FAILED = "failed"
    ARCHIVED = "archived"


class KnowledgeAccessScope(StrEnum):
    """Visibility scope controlling which agents can retrieve a document."""

    PUBLIC = "public"
    INTERNAL = "internal"


class KnowledgeDocumentRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Metadata and versioning record for an ingested knowledge document."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN "
            "('uploaded', 'pending', 'processing', 'indexed', 'failed', 'archived')",
            name="valid_knowledge_doc_status",
        ),
        CheckConstraint(
            "access_scope IN ('public', 'internal')",
            name="valid_knowledge_access_scope",
        ),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    source_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    access_scope: Mapped[str] = mapped_column(
        String(32), nullable=False, default=KnowledgeAccessScope.PUBLIC.value
    )
    processing_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=KnowledgeDocumentStatus.UPLOADED.value,
        index=True,
    )
    error_category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    embedding_dimension: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    chunks: Mapped[list[KnowledgeChunkRecord]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class KnowledgeChunkRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Chunked text and pgvector embedding tied to a specific document version."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "document_version",
            "chunk_index",
            name="uq_knowledge_chunks_doc_ver_idx",
        ),
        Index(
            "ix_knowledge_chunks_filter",
            "product_id",
            "is_published",
            "access_scope",
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_version: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    heading: Mapped[str | None] = mapped_column(String(255), nullable=True)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    access_scope: Mapped[str] = mapped_column(
        String(32), nullable=False, default=KnowledgeAccessScope.PUBLIC.value
    )
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(DEFAULT_EMBEDDING_DIMENSION),
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )

    document: Mapped[KnowledgeDocumentRecord] = relationship(back_populates="chunks")
