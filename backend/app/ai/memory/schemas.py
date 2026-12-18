"""Pydantic v2 schemas for Phase 8.4 conversation memory and extraction."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.memory.models import MemoryCategory, MemoryConsentStatus, MemoryType


class ShortTermMemorySnapshot(BaseModel):
    """Active conversation context stored in Redis with graceful fallback."""

    conversation_id: str
    user_id: str
    recent_messages: list[dict[str, str]] = Field(default_factory=list)
    current_question: str | None = None
    detected_intent: str | None = None
    extracted_entities: dict[str, Any] = Field(default_factory=dict)
    current_agent: str | None = None
    pending_clarification: str | None = None
    tool_results: dict[str, Any] = Field(default_factory=dict)
    summary: str | None = None
    updated_at: datetime


class ConversationSummary(BaseModel):
    """Serialized conversation summary record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: str
    user_id: uuid.UUID
    summary_text: str
    main_topics: list[str]
    resolved_issues: list[str]
    pending_issues: list[str]
    referenced_ids: dict[str, Any]
    version: int
    created_at: datetime
    updated_at: datetime


class MemoryCandidate(BaseModel):
    """Validated candidate memory produced by extraction before authorization."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    memory_type: MemoryType
    category: MemoryCategory
    content: str = Field(min_length=3, max_length=500)
    structured_value: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    ttl_days: int | None = Field(default=None, ge=1, le=365)


class MemoryExtractionOutput(BaseModel):
    """Structured Groq output for conversation summarization and memory extraction."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    summary_text: str = Field(min_length=1, max_length=1500)
    main_topics: list[str] = Field(default_factory=list, max_length=10)
    resolved_issues: list[str] = Field(default_factory=list, max_length=10)
    pending_issues: list[str] = Field(default_factory=list, max_length=10)
    candidates: list[MemoryCandidate] = Field(default_factory=list, max_length=10)


class CustomerMemoryItem(BaseModel):
    """Serialized customer memory entry (never exposed across customers)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    conversation_id: str | None
    memory_type: MemoryType
    category: MemoryCategory
    content: str
    structured_value: dict[str, Any]
    source_reference: str
    confidence: float
    consent_status: MemoryConsentStatus
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MemoryContextBundle(BaseModel):
    """Bounded memory context loaded for Supervisor and specialized agents."""

    short_term: ShortTermMemorySnapshot | None = None
    latest_summary: ConversationSummary | None = None
    memories: list[CustomerMemoryItem] = Field(default_factory=list)
    cache_hit: bool = False
    memory_available: bool = True


class MemoryDeleteResult(BaseModel):
    """Confirmation of customer memory deletion across DB, vector, and cache."""

    deleted_count: int
    summaries_deleted: int
    cache_cleared: bool
    confirmed: bool
