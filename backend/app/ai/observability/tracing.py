"""Async-safe distributed tracing with contextvars and optional OpenTelemetry bridge."""

from __future__ import annotations

import contextvars
import importlib.util
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from app.ai.observability.redaction import redact_attributes
from app.core.logging import get_logger

logger = get_logger("app.ai.observability.tracing")

SpanComponent = Literal[
    "http",
    "supervisor",
    "agent",
    "langgraph",
    "groq",
    "rag",
    "tool",
    "memory",
    "approval",
]


class TraceContext(BaseModel):
    """Propagated trace context across async tasks and Celery workers."""

    trace_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    span_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    parent_span_id: str | None = None
    correlation_id: str | None = None
    conversation_id: str | None = None
    execution_id: str | None = None


class SpanRecord(BaseModel):
    """Completed telemetry span with redacted attributes."""

    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    name: str
    component: SpanComponent
    status: Literal["ok", "error"] = "ok"
    duration_ms: float = 0.0
    attributes: dict[str, Any] = Field(default_factory=dict)
    events: list[str] = Field(default_factory=list)
    started_at: datetime
    ended_at: datetime


class SpanExporterPort(Protocol):
    """Exporter interface for completed spans."""

    def export(self, span: SpanRecord) -> None: ...


class InMemorySpanExporter:
    """In-memory span exporter for offline unit tests and diagnostics."""

    def __init__(self) -> None:
        self.spans: list[SpanRecord] = []

    def export(self, span: SpanRecord) -> None:
        self.spans.append(span)


_TRACE_CTX_VAR: contextvars.ContextVar[TraceContext | None] = contextvars.ContextVar(
    "ai_trace_context", default=None
)


def get_current_trace_context() -> TraceContext | None:
    """Return the active async-scoped TraceContext, if any."""
    return _TRACE_CTX_VAR.get()


def extract_celery_trace_headers() -> dict[str, str]:
    """Serialize active trace context for Celery task propagation."""
    ctx = _TRACE_CTX_VAR.get()
    if ctx is None:
        return {}
    headers = {"trace_id": ctx.trace_id, "parent_span_id": ctx.span_id}
    if ctx.correlation_id:
        headers["correlation_id"] = ctx.correlation_id
    if ctx.conversation_id:
        headers["conversation_id"] = ctx.conversation_id
    return headers


@contextmanager
def bind_celery_trace_context(headers: dict[str, str] | None) -> Iterator[TraceContext]:
    """Restore propagated trace context inside a Celery worker."""
    data = headers or {}
    ctx = TraceContext(
        trace_id=data.get("trace_id") or uuid.uuid4().hex,
        parent_span_id=data.get("parent_span_id"),
        correlation_id=data.get("correlation_id"),
        conversation_id=data.get("conversation_id"),
    )
    token = _TRACE_CTX_VAR.set(ctx)
    try:
        yield ctx
    finally:
        _TRACE_CTX_VAR.reset(token)


class AITracer:
    """Non-blocking distributed tracer with parent-child span nesting."""

    def __init__(self, *, exporter: SpanExporterPort | None = None) -> None:
        self._exporter: SpanExporterPort = exporter or InMemorySpanExporter()

    @staticmethod
    def otel_available() -> bool:
        return importlib.util.find_spec("opentelemetry") is not None

    @contextmanager
    def start_span(
        self,
        name: str,
        *,
        component: SpanComponent,
        attributes: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        conversation_id: str | None = None,
        execution_id: str | None = None,
    ) -> Iterator[SpanRecord]:
        parent = _TRACE_CTX_VAR.get()
        trace_id = parent.trace_id if parent is not None else uuid.uuid4().hex
        span_id = uuid.uuid4().hex[:16]
        parent_span_id = parent.span_id if parent is not None else None

        child_ctx = TraceContext(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            correlation_id=correlation_id or (parent.correlation_id if parent else None),
            conversation_id=conversation_id
            or (parent.conversation_id if parent else None),
            execution_id=execution_id or (parent.execution_id if parent else None),
        )
        token = _TRACE_CTX_VAR.set(child_ctx)
        started_at = datetime.now(UTC)
        t0 = time.perf_counter()

        span = SpanRecord(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            name=name,
            component=component,
            attributes=redact_attributes(attributes or {}),
            started_at=started_at,
            ended_at=started_at,
        )
        try:
            yield span
        except Exception as exc:
            span.status = "error"
            span.attributes["error_type"] = type(exc).__name__
            raise
        finally:
            span.duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            span.ended_at = datetime.now(UTC)
            span.attributes = redact_attributes(span.attributes)
            _TRACE_CTX_VAR.reset(token)
            try:
                self._exporter.export(span)
            except Exception as exp_exc:
                # Never allow telemetry exporter failure to break customer requests.
                logger.warning("ai.span_export_failed", error=str(exp_exc))
