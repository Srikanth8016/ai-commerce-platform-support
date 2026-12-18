"""Unified AIObservabilityHub integrating tracing, Prometheus, usage, and logs."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.ai.observability.metrics import AIMetrics
from app.ai.observability.redaction import classify_error, redact_attributes
from app.ai.observability.tracing import AITracer, SpanComponent, SpanRecord
from app.ai.observability.usage import TokenUsageTracker
from app.core.logging import get_logger

logger = get_logger("app.ai.observability.hub")


class AIObservabilityHub:
    """Centralized, non-blocking instrumentation for Supervisor, LLM, RAG, Tools, and Memory."""

    def __init__(
        self,
        *,
        tracer: AITracer | None = None,
        metrics: AIMetrics | None = None,
        usage_tracker: TokenUsageTracker | None = None,
    ) -> None:
        self.tracer = tracer or AITracer()
        self.metrics = metrics or AIMetrics()
        self.usage = usage_tracker or TokenUsageTracker()

    @contextmanager
    def trace_operation(
        self,
        name: str,
        *,
        component: SpanComponent,
        attributes: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        conversation_id: str | None = None,
        execution_id: str | None = None,
    ) -> Iterator[SpanRecord]:
        with self.tracer.start_span(
            name,
            component=component,
            attributes=attributes,
            correlation_id=correlation_id,
            conversation_id=conversation_id,
            execution_id=execution_id,
        ) as span:
            yield span

    def record_agent_execution(
        self,
        *,
        agent_id: str,
        outcome: str,
        duration_ms: float,
        handoff_to: str | None = None,
        escalation_reason_category: str | None = None,
    ) -> None:
        try:
            self.metrics.agent_executions.labels(agent_id=agent_id, outcome=outcome).inc()
            self.metrics.agent_duration.labels(agent_id=agent_id).observe(
                max(0.0, duration_ms / 1000.0)
            )
            if handoff_to:
                self.metrics.agent_handoffs.labels(
                    from_agent=agent_id, to_agent=handoff_to
                ).inc()
            if escalation_reason_category:
                self.metrics.agent_escalations.labels(
                    agent_id=agent_id,
                    reason_category=escalation_reason_category,
                ).inc()
        except Exception as exc:
            logger.warning("ai.metrics_agent_failed", error=str(exc))

    def record_llm_call(
        self,
        *,
        conversation_id: str,
        execution_id: str,
        agent_name: str,
        model: str,
        outcome: str,
        duration_ms: float,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        total_tokens: int | None = None,
        retries: int = 0,
        rate_limited: bool = False,
    ) -> None:
        try:
            self.metrics.llm_requests.labels(model=model, outcome=outcome).inc()
            self.metrics.llm_duration.labels(model=model).observe(
                max(0.0, duration_ms / 1000.0)
            )
            if retries > 0:
                self.metrics.llm_retries.labels(model=model).inc(retries)
            if rate_limited:
                self.metrics.llm_rate_limits.labels(model=model).inc()
            if input_tokens is not None:
                self.metrics.llm_tokens.labels(
                    model=model, token_type="input"
                ).inc(input_tokens)
            if output_tokens is not None:
                self.metrics.llm_tokens.labels(
                    model=model, token_type="output"
                ).inc(output_tokens)
            self.usage.record(
                conversation_id=conversation_id,
                execution_id=execution_id,
                agent_name=agent_name,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
            )
        except Exception as exc:
            logger.warning("ai.metrics_llm_failed", error=str(exc))

    def record_rag_retrieval(
        self,
        *,
        strategy: str,
        cache_hit: bool,
        empty: bool,
        duration_ms: float,
        citation_valid: bool = True,
    ) -> None:
        try:
            self.metrics.rag_retrievals.labels(
                strategy=strategy,
                cache_hit=str(cache_hit).lower(),
                empty=str(empty).lower(),
            ).inc()
            self.metrics.rag_duration.labels(strategy=strategy).observe(
                max(0.0, duration_ms / 1000.0)
            )
            if not citation_valid:
                self.metrics.rag_citation_failures.inc()
        except Exception as exc:
            logger.warning("ai.metrics_rag_failed", error=str(exc))

    def record_tool_execution(
        self,
        *,
        tool_name: str,
        status: str,
        duration_ms: float,
        permission_denied: bool = False,
        approval_required: bool = False,
        error_category: str | None = None,
    ) -> None:
        try:
            self.metrics.tool_executions.labels(
                tool_name=tool_name, status=status
            ).inc()
            self.metrics.tool_duration.labels(tool_name=tool_name).observe(
                max(0.0, duration_ms / 1000.0)
            )
            if permission_denied:
                self.metrics.tool_permission_denials.labels(tool_name=tool_name).inc()
                logger.warning(
                    "ai.security_tool_permission_denied",
                    tool_name=tool_name,
                    error_category=classify_error(error_category or "permission_denied"),
                )
            if approval_required:
                self.metrics.tool_approvals_required.labels(tool_name=tool_name).inc()
        except Exception as exc:
            logger.warning("ai.metrics_tool_failed", error=str(exc))

    @staticmethod
    def safe_log_event(event: str, **fields: Any) -> None:
        logger.info(event, **redact_attributes(fields))
