"""Notification port for HITL approval lifecycle events (safe fallback)."""

from __future__ import annotations

from typing import Protocol

from app.core.logging import get_logger

logger = get_logger("app.ai.approvals.notifications")


class ApprovalNotificationPort(Protocol):
    """Abstraction for notifying reviewers/customers without leaking secrets."""

    async def notify(
        self,
        *,
        event_type: str,
        approval_id: str,
        operation_type: str,
        status: str,
        recipient_id: str | None = None,
    ) -> None: ...


class LoggingApprovalNotifier:
    """Structured-logging notifier used when no email/webhook provider is configured."""

    async def notify(
        self,
        *,
        event_type: str,
        approval_id: str,
        operation_type: str,
        status: str,
        recipient_id: str | None = None,
    ) -> None:
        logger.info(
            "hitl.approval_notification",
            event_type=event_type,
            approval_id=approval_id,
            operation_type=operation_type,
            status=status,
            recipient_id=recipient_id,
        )
