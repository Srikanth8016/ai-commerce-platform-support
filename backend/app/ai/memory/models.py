"""SQLAlchemy ORM models for conversation summaries and customer memory."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.ai.rag.models import DEFAULT_EMBEDDING_DIMENSION
from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MemoryType(StrEnum):
    """Supported memory tiers."""

    SHORT_TERM = "short_term"
    SUMMARY = "summary"
    LONG_TERM = "long_term"
    EPISODIC = "episodic"


class MemoryCategory(StrEnum):
    """Controlled memory categories."""

    PRODUCT_PREFERENCE = "product_preference"
    CATEGORY_PREFERENCE = "category_preference"
    LANGUAGE_PREFERENCE = "language_preference"
    COMMUNICATION_PREFERENCE = "communication_preference"
    PRODUCT_REQUIREMENT = "product_requirement"
    UNRESOLVED_ISSUE = "unresolved_issue"
    ORDER_REFERENCE = "order_reference"
    RETURN_REFERENCE = "return_reference"
    REFUND_REFERENCE = "refund_reference"
    GENERAL_CONTEXT = "general_context"


class MemoryConsentStatus(StrEnum):
    """Consent/eligibility status for storing customer memory."""

    GRANTED = "granted"
    NOT_REQUIRED = "not_required"
    REVOKED = "revoked"


class ConversationSummaryRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Compact durable summary of a customer conversation."""

    __tablename__ = "ai_conversation_summaries"
    __table_args__ = (
        Index(
            "ix_ai_conv_summaries_user_conv",
            "user_id",
            "conversation_id",
        ),
    )

    conversation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    main_topics: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    resolved_issues: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    pending_issues: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    referenced_ids: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class CustomerMemoryRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer-isolated long-term and episodic memory entries."""

    __tablename__ = "ai_customer_memories"
    __table_args__ = (
        CheckConstraint(
            "memory_type IN ('short_term', 'summary', 'long_term', 'episodic')",
            name="valid_ai_memory_type",
        ),
        CheckConstraint(
            "consent_status IN ('granted', 'not_required', 'revoked')",
            name="valid_ai_memory_consent",
        ),
        Index(
            "ix_ai_customer_memories_lookup",
            "user_id",
            "memory_type",
            "category",
            "is_deleted",
        ),
        Index("ix_ai_customer_memories_expires_at", "expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    memory_type: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    structured_value: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    source_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    consent_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=MemoryConsentStatus.NOT_REQUIRED.value
    )
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(DEFAULT_EMBEDDING_DIMENSION), nullable=True
    )
