"""Security event recording integrated with structlog and Prometheus metrics."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from prometheus_client import CollectorRegistry, Counter
from pydantic import BaseModel, Field

from app.core.logging import get_logger

logger = get_logger("app.ai.guardrails.security")

SecurityEventCategory = Literal[
    "prompt_injection_attempt",
    "unauthorized_tool_request",
    "cross_customer_access_attempt",
    "pii_exposure_prevention",
    "approval_bypass_attempt",
    "invalid_structured_output",
    "restricted_document_access",
    "suspicious_mcp_response",
    "business_policy_violation",
]

SecuritySeverity = Literal["low", "medium", "high", "critical"]


class SecurityEventRecord(BaseModel):
    """Audit record for AI security detections without storing raw attack payloads."""

    event_id: str = Field(default_factory=lambda: f"sec-{uuid.uuid4().hex[:10]}")
    category: SecurityEventCategory
    severity: SecuritySeverity
    agent_execution_id: str | None = None
    tool_execution_id: str | None = None
    correlation_id: str | None = None
    detection_result: str
    enforcement_action: str
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SecurityEventRecorder:
    """Records security events and bounded-cardinality Prometheus counters."""

    def __init__(self, *, registry: CollectorRegistry | None = None) -> None:
        self.events: list[SecurityEventRecord] = []
        self._counter: Counter | None = None
        if registry is not None:
            self._counter = Counter(
                "ai_guardrail_events_total",
                "Total AI security guardrail enforcement events",
                ["category", "severity", "action"],
                registry=registry,
            )

    def record(
        self,
        *,
        category: SecurityEventCategory,
        severity: SecuritySeverity,
        detection_result: str,
        enforcement_action: str,
        agent_execution_id: str | None = None,
        tool_execution_id: str | None = None,
        correlation_id: str | None = None,
    ) -> SecurityEventRecord:
        ev = SecurityEventRecord(
            category=category,
            severity=severity,
            agent_execution_id=agent_execution_id,
            tool_execution_id=tool_execution_id,
            correlation_id=correlation_id,
            detection_result=detection_result,
            enforcement_action=enforcement_action,
        )
        self.events.append(ev)
        if self._counter is not None:
            self._counter.labels(
                category=category,
                severity=severity,
                action=enforcement_action,
            ).inc()
        logger.warning(
            "ai.security_event",
            event_id=ev.event_id,
            category=ev.category,
            severity=ev.severity,
            agent_execution_id=ev.agent_execution_id,
            tool_execution_id=ev.tool_execution_id,
            correlation_id=ev.correlation_id,
            enforcement_action=ev.enforcement_action,
        )
        return ev
