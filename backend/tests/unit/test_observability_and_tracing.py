"""Isolated unit tests for Phase 8.7 AI Observability & Distributed Tracing."""

from __future__ import annotations

import asyncio

from prometheus_client import CollectorRegistry

from app.ai.observability import (
    AIMetrics,
    AIObservabilityHub,
    AITracer,
    InMemorySpanExporter,
    ModelPricingRate,
    SpanRecord,
    TokenUsageTracker,
    bind_celery_trace_context,
    classify_error,
    extract_celery_trace_headers,
    get_current_trace_context,
    redact_attributes,
    redact_text,
)


async def test_trace_propagation_async_nesting_and_celery_headers() -> None:
    exporter = InMemorySpanExporter()
    tracer = AITracer(exporter=exporter)

    with tracer.start_span(
        "supervisor.run",
        component="supervisor",
        correlation_id="corr-1",
        conversation_id="conv-1",
        execution_id="exec-1",
    ) as parent_span:
        async def _child_task() -> dict[str, str]:
            with tracer.start_span("agent.execute", component="agent") as child_span:
                assert child_span.trace_id == parent_span.trace_id
                assert child_span.parent_span_id == parent_span.span_id
                return extract_celery_trace_headers()

        headers = await asyncio.create_task(_child_task())
        assert headers["trace_id"] == parent_span.trace_id
        assert headers["correlation_id"] == "corr-1"

    assert len(exporter.spans) == 2
    assert get_current_trace_context() is None

    # Restore inside Celery worker context
    with bind_celery_trace_context(headers) as restored:
        assert restored.trace_id == parent_span.trace_id
        assert restored.parent_span_id == headers["parent_span_id"]
        with tracer.start_span("celery.rag_ingest", component="rag") as worker_span:
            assert worker_span.trace_id == parent_span.trace_id


def test_metrics_cardinality_usage_cost_and_redaction() -> None:
    reg = CollectorRegistry()
    metrics = AIMetrics(registry=reg)
    tracker = TokenUsageTracker(
        pricing_rates={
            "llama-3.3-70b-versatile": ModelPricingRate(
                input_per_1m_usd=0.59,
                output_per_1m_usd=0.79,
            )
        }
    )
    hub = AIObservabilityHub(metrics=metrics, usage_tracker=tracker)

    # Verify bounded labels (no user_id / conversation_id / order_id in labelnames)
    for metric in (
        metrics.agent_executions,
        metrics.llm_requests,
        metrics.rag_retrievals,
        metrics.tool_executions,
    ):
        for forbidden in ("user_id", "customer_id", "order_id", "conversation_id"):
            assert forbidden not in metric._labelnames

    hub.record_agent_execution(
        agent_id="product-agent",
        outcome="completed",
        duration_ms=42.0,
        handoff_to="shopping-agent",
        escalation_reason_category=None,
    )
    hub.record_llm_call(
        conversation_id="conv-1",
        execution_id="exec-1",
        agent_name="product-agent",
        model="llama-3.3-70b-versatile",
        outcome="ok",
        duration_ms=120.0,
        input_tokens=1000,
        output_tokens=500,
        retries=1,
    )
    # Missing token counts -> not invented
    hub.record_llm_call(
        conversation_id="conv-2",
        execution_id="exec-2",
        agent_name="support-agent",
        model="unpriced-model",
        outcome="ok",
        duration_ms=50.0,
        input_tokens=None,
        output_tokens=None,
    )
    hub.record_rag_retrieval(
        strategy="hybrid",
        cache_hit=False,
        empty=False,
        duration_ms=18.5,
        citation_valid=False,
    )
    hub.record_tool_execution(
        tool_name="refund.execute",
        status="denied",
        duration_ms=3.0,
        permission_denied=True,
        approval_required=True,
        error_category="permission_denied",
    )

    conv1_usage = tracker.summarize(conversation_id="conv-1")
    assert conv1_usage.total_tokens == 1500
    assert conv1_usage.estimated_cost_usd is not None
    conv2_usage = tracker.summarize(conversation_id="conv-2")
    assert conv2_usage.total_tokens is None
    assert conv2_usage.estimated_cost_usd is None

    # Sensitive data redaction & error classification
    redacted = redact_attributes(
        {
            "api_key": "gsk_supersecret123456",
            "note": "Bearer tok_abcdef1234567890 card 4111 1111 1111 1111",
        }
    )
    assert redacted["api_key"] == "[REDACTED]"
    assert "tok_abcdef" not in redacted["note"]
    assert "4111" not in redact_text("4111 1111 1111 1111")
    assert classify_error("LLMRateLimitError") == "rate_limit"


def test_telemetry_exporter_failure_never_breaks_request() -> None:
    class _BrokenExporter:
        def export(self, span: SpanRecord) -> None:
            del span
            raise RuntimeError("Telemetry backend unreachable")

    tracer = AITracer(exporter=_BrokenExporter())
    with tracer.start_span("safe.op", component="supervisor") as span:
        span.attributes["ok"] = True
    assert span.status == "ok"
