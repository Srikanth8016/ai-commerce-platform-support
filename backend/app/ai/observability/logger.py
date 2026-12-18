"""Structured observability logging for AI agent executions."""

from __future__ import annotations

from app.core.logging import get_logger

logger = get_logger("app.ai.observability")


class AiObservabilityService:
    """Logs safe AI execution telemetry without secrets or raw PII."""

    @staticmethod
    def log_execution_started(
        *,
        execution_id: str,
        correlation_id: str,
        conversation_id: str,
        agent_id: str,
        model: str | None = None,
    ) -> None:
        logger.info(
            "ai_execution_started",
            execution_id=execution_id,
            correlation_id=correlation_id,
            conversation_id=conversation_id,
            agent_id=agent_id,
            model=model,
        )

    @staticmethod
    def log_execution_completed(
        *,
        execution_id: str,
        correlation_id: str,
        conversation_id: str,
        agent_id: str,
        duration_ms: float,
        outcome: str,
        model: str | None = None,
        total_tokens: int | None = None,
    ) -> None:
        logger.info(
            "ai_execution_completed",
            execution_id=execution_id,
            correlation_id=correlation_id,
            conversation_id=conversation_id,
            agent_id=agent_id,
            duration_ms=round(duration_ms, 2),
            outcome=outcome,
            model=model,
            total_tokens=total_tokens,
        )

    @staticmethod
    def log_execution_failed(
        *,
        execution_id: str,
        correlation_id: str,
        conversation_id: str,
        agent_id: str,
        duration_ms: float,
        error_category: str,
    ) -> None:
        logger.warning(
            "ai_execution_failed",
            execution_id=execution_id,
            correlation_id=correlation_id,
            conversation_id=conversation_id,
            agent_id=agent_id,
            duration_ms=round(duration_ms, 2),
            error_category=error_category,
        )

    @staticmethod
    def log_guardrail_triggered(
        *,
        execution_id: str,
        correlation_id: str,
        agent_id: str,
        reason: str,
    ) -> None:
        logger.warning(
            "ai_guardrail_triggered",
            execution_id=execution_id,
            correlation_id=correlation_id,
            agent_id=agent_id,
            reason=reason,
        )
