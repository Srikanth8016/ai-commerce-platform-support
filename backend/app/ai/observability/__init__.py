"""Production AI observability, distributed tracing, metrics, and cost tracking."""

from app.ai.observability.instrumentation import AIObservabilityHub
from app.ai.observability.logger import AiObservabilityService
from app.ai.observability.metrics import AIMetrics
from app.ai.observability.redaction import (
    classify_error,
    redact_attributes,
    redact_text,
)
from app.ai.observability.tracing import (
    AITracer,
    InMemorySpanExporter,
    SpanComponent,
    SpanExporterPort,
    SpanRecord,
    TraceContext,
    bind_celery_trace_context,
    extract_celery_trace_headers,
    get_current_trace_context,
)
from app.ai.observability.usage import (
    ModelPricingRate,
    TokenUsageTracker,
    UsageAggregation,
    UsageRecord,
)

__all__ = [
    "AIMetrics",
    "AIObservabilityHub",
    "AITracer",
    "AiObservabilityService",
    "InMemorySpanExporter",
    "ModelPricingRate",
    "SpanComponent",
    "SpanExporterPort",
    "SpanRecord",
    "TokenUsageTracker",
    "TraceContext",
    "UsageAggregation",
    "UsageRecord",
    "bind_celery_trace_context",
    "classify_error",
    "extract_celery_trace_headers",
    "get_current_trace_context",
    "redact_attributes",
    "redact_text",
]
