"""Production HITL approval service with state machine, revalidation, and resume."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.approvals.models import (
    ALLOWED_APPROVAL_TRANSITIONS,
    HITLApprovalHistoryRecord,
    HITLApprovalRecord,
    HITLApprovalStatus,
)
from app.ai.approvals.notifications import (
    ApprovalNotificationPort,
    LoggingApprovalNotifier,
)
from app.ai.approvals.policy import ApprovalPolicyEngine
from app.ai.approvals.repository import ApprovalRepository
from app.ai.approvals.schemas import (
    ApprovalCreateRequest,
    ApprovalHistoryResponse,
    ApprovalListResponse,
    ApprovalPolicyConfig,
    ApprovalResponse,
)
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.logging import get_logger

logger = get_logger("app.ai.approvals.service")


def compute_approval_fingerprint(
    *, operation_type: str, payload_summary: dict[str, Any]
) -> str:
    """Compute SHA-256 fingerprint binding an approval to its exact payload."""
    encoded = json.dumps(
        {"op": operation_type, "payload": payload_summary},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ApprovalRepoPort(Protocol):
    """Repository protocol for HITL approvals."""

    async def add_approval(self, record: HITLApprovalRecord) -> HITLApprovalRecord: ...
    async def add_history(
        self, entry: HITLApprovalHistoryRecord
    ) -> HITLApprovalHistoryRecord: ...
    async def get_by_id(
        self, approval_id: uuid.UUID, *, for_update: bool = False
    ) -> HITLApprovalRecord | None: ...
    async def get_by_request_id(
        self, request_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None: ...
    async def get_by_thread_id(
        self, thread_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None: ...
    async def list_approvals(
        self,
        *,
        status: HITLApprovalStatus | None = None,
        operation_type: str | None = None,
        assigned_reviewer_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[HITLApprovalRecord], int]: ...
    async def list_history(
        self, approval_id: uuid.UUID
    ) -> list[HITLApprovalHistoryRecord]: ...
    async def save(self, record: HITLApprovalRecord) -> HITLApprovalRecord: ...


class HITLApprovalService:
    """Manages persistent HITL approvals, transitions, revalidation, and workflow resume."""

    def __init__(
        self,
        *,
        session: AsyncSession | None = None,
        repository: ApprovalRepoPort | None = None,
        policy_config: ApprovalPolicyConfig | None = None,
        notifier: ApprovalNotificationPort | None = None,
    ) -> None:
        self._session = session
        if repository is not None:
            self._repo: ApprovalRepoPort = repository
        elif session is not None:
            self._repo = ApprovalRepository(session)
        else:
            raise ValueError("Either session or repository must be provided.")
        self._config = policy_config or ApprovalPolicyConfig()
        self._policy = ApprovalPolicyEngine(self._config)
        self._notifier: ApprovalNotificationPort = notifier or LoggingApprovalNotifier()

    async def _commit(self) -> None:
        if self._session is not None:
            await self._session.commit()

    async def _safe_notify(
        self,
        *,
        event_type: str,
        approval: HITLApprovalRecord,
        recipient_id: str | None = None,
    ) -> None:
        try:
            await self._notifier.notify(
                event_type=event_type,
                approval_id=str(approval.id),
                operation_type=approval.operation_type,
                status=approval.status,
                recipient_id=recipient_id,
            )
        except Exception as exc:
            # Notification failure must never lose or roll back an approval record.
            logger.warning(
                "hitl.notification_failed",
                approval_id=str(approval.id),
                event_type=event_type,
                error=str(exc),
            )

    @staticmethod
    def _ensure_not_expired(record: HITLApprovalRecord) -> None:
        exp = record.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        if datetime.now(UTC) > exp:
            raise ConflictError("Approval request has expired.")

    async def _transition(
        self,
        *,
        record: HITLApprovalRecord,
        target: HITLApprovalStatus,
        actor_id: uuid.UUID | None,
        actor_type: str,
        decision: str | None = None,
        comment: str | None = None,
    ) -> HITLApprovalRecord:
        current = HITLApprovalStatus(record.status)
        allowed = ALLOWED_APPROVAL_TRANSITIONS.get(current, frozenset())
        if target not in allowed:
            raise ConflictError(
                f"Invalid approval transition from '{current.value}' to '{target.value}'."
            )
        record.status = target.value
        await self._repo.save(record)
        await self._repo.add_history(
            HITLApprovalHistoryRecord(
                id=uuid.uuid4(),
                approval_id=record.id,
                actor_id=actor_id,
                actor_type=actor_type,
                previous_status=current.value,
                new_status=target.value,
                decision=decision,
                comment=comment,
            )
        )
        return record

    async def create_approval_request(
        self, payload: ApprovalCreateRequest
    ) -> tuple[ApprovalResponse, bool]:
        """Idempotently create a persistent approval & LangGraph checkpoint."""
        existing = await self._repo.get_by_request_id(
            payload.request_id, for_update=True
        )
        if existing is not None:
            return ApprovalResponse.model_validate(existing), False

        policy = self._policy.evaluate(
            operation_type=payload.operation_type,
            amount=payload.amount,
            is_exception=payload.is_exception,
        )
        now = datetime.now(UTC)
        fingerprint = compute_approval_fingerprint(
            operation_type=payload.operation_type,
            payload_summary=payload.payload_summary,
        )
        record = HITLApprovalRecord(
            id=uuid.uuid4(),
            request_id=payload.request_id,
            operation_type=payload.operation_type,
            requested_action=payload.requested_action,
            requesting_agent=payload.requesting_agent,
            requesting_user_id=payload.requesting_user_id,
            customer_id=payload.customer_id,
            related_entity_type=payload.related_entity_type,
            related_entity_ref=payload.related_entity_ref,
            risk_level=policy.risk_level,
            payload_summary=payload.payload_summary,
            request_fingerprint=fingerprint,
            status=HITLApprovalStatus.PENDING.value,
            required_permission=policy.required_permission,
            policy_applied=policy.policy_name,
            thread_id=payload.thread_id,
            checkpoint_state=payload.checkpoint_state,
            trace_id=payload.trace_id,
            correlation_id=payload.correlation_id,
            expires_at=now + timedelta(minutes=self._config.default_ttl_minutes),
            created_at=now,
            updated_at=now,
        )
        await self._repo.add_approval(record)
        await self._repo.add_history(
            HITLApprovalHistoryRecord(
                id=uuid.uuid4(),
                approval_id=record.id,
                actor_id=payload.requesting_user_id,
                actor_type="system",
                previous_status="new",
                new_status=HITLApprovalStatus.PENDING.value,
                decision=None,
                comment=policy.reason,
            )
        )
        await self._commit()
        await self._safe_notify(event_type="approval_requested", approval=record)
        return ApprovalResponse.model_validate(record), True

    async def list_approvals(
        self,
        *,
        status: HITLApprovalStatus | None = None,
        operation_type: str | None = None,
        assigned_reviewer_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ApprovalListResponse:
        items, total = await self._repo.list_approvals(
            status=status,
            operation_type=operation_type,
            assigned_reviewer_id=assigned_reviewer_id,
            limit=limit,
            offset=offset,
        )
        return ApprovalListResponse(
            items=[ApprovalResponse.model_validate(i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_approval(self, approval_id: uuid.UUID) -> ApprovalResponse:
        rec = await self._repo.get_by_id(approval_id)
        if rec is None:
            raise NotFoundError("Approval request not found.")
        return ApprovalResponse.model_validate(rec)

    async def get_history(
        self, approval_id: uuid.UUID
    ) -> list[ApprovalHistoryResponse]:
        rec = await self._repo.get_by_id(approval_id)
        if rec is None:
            raise NotFoundError("Approval request not found.")
        rows = await self._repo.list_history(approval_id)
        return [ApprovalHistoryResponse.model_validate(r) for r in rows]

    async def assign_reviewer(
        self,
        *,
        approval_id: uuid.UUID,
        reviewer_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> ApprovalResponse:
        rec = await self._repo.get_by_id(approval_id, for_update=True)
        if rec is None:
            raise NotFoundError("Approval request not found.")
        self._ensure_not_expired(rec)
        rec.assigned_reviewer_id = reviewer_id
        await self._transition(
            record=rec,
            target=HITLApprovalStatus.ASSIGNED,
            actor_id=actor_id,
            actor_type="human",
            comment=f"Assigned to reviewer {reviewer_id}",
        )
        await self._commit()
        await self._safe_notify(
            event_type="approval_assigned",
            approval=rec,
            recipient_id=str(reviewer_id),
        )
        return ApprovalResponse.model_validate(rec)

    async def decide(
        self,
        *,
        approval_id: uuid.UUID,
        decision: HITLApprovalStatus,
        reviewer_id: uuid.UUID,
        comment: str,
        is_human_authorized: bool = True,
    ) -> ApprovalResponse:
        if not is_human_authorized:
            raise ForbiddenError("Only authorized human reviewers can decide approvals.")
        if decision not in (
            HITLApprovalStatus.APPROVED,
            HITLApprovalStatus.REJECTED,
            HITLApprovalStatus.CHANGES_REQUESTED,
        ):
            raise ConflictError(f"Unsupported human decision '{decision.value}'.")

        rec = await self._repo.get_by_id(approval_id, for_update=True)
        if rec is None:
            raise NotFoundError("Approval request not found.")

        try:
            self._ensure_not_expired(rec)
        except ConflictError:
            if rec.status in (
                HITLApprovalStatus.PENDING.value,
                HITLApprovalStatus.ASSIGNED.value,
            ):
                await self._transition(
                    record=rec,
                    target=HITLApprovalStatus.EXPIRED,
                    actor_id=None,
                    actor_type="system",
                    comment="Approval expired prior to decision.",
                )
                await self._commit()
                await self._safe_notify(event_type="approval_expired", approval=rec)
            raise

        if (
            not self._config.allow_self_approval
            and rec.requesting_user_id is not None
            and rec.requesting_user_id == reviewer_id
        ):
            raise ForbiddenError("Self-approval is prohibited by approval policy.")

        rec.reviewer_decision = decision.value
        rec.reviewer_comments = comment
        rec.decided_at = datetime.now(UTC)
        await self._transition(
            record=rec,
            target=decision,
            actor_id=reviewer_id,
            actor_type="human",
            decision=decision.value,
            comment=comment,
        )
        await self._commit()
        await self._safe_notify(event_type=f"approval_{decision.value}", approval=rec)
        return ApprovalResponse.model_validate(rec)

    async def cancel(
        self,
        *,
        approval_id: uuid.UUID,
        actor_id: uuid.UUID,
        comment: str,
    ) -> ApprovalResponse:
        rec = await self._repo.get_by_id(approval_id, for_update=True)
        if rec is None:
            raise NotFoundError("Approval request not found.")
        await self._transition(
            record=rec,
            target=HITLApprovalStatus.CANCELLED,
            actor_id=actor_id,
            actor_type="human",
            decision="cancelled",
            comment=comment,
        )
        await self._commit()
        return ApprovalResponse.model_validate(rec)

    async def execute_approved(
        self,
        *,
        approval_id: uuid.UUID,
        expected_payload: dict[str, Any],
        executor_fn: Callable[[HITLApprovalRecord], Awaitable[str]],
        revalidate_fn: Callable[[HITLApprovalRecord], Awaitable[None]] | None = None,
    ) -> ApprovalResponse:
        """Execute an approved request once after revalidating state, expiry, and payload."""
        rec = await self._repo.get_by_id(approval_id, for_update=True)
        if rec is None:
            raise NotFoundError("Approval request not found.")

        if rec.status == HITLApprovalStatus.COMPLETED.value:
            return ApprovalResponse.model_validate(rec)

        if rec.status != HITLApprovalStatus.APPROVED.value:
            raise ForbiddenError(
                f"Approval is in '{rec.status}' status and cannot be executed."
            )

        self._ensure_not_expired(rec)
        expected_fp = compute_approval_fingerprint(
            operation_type=rec.operation_type,
            payload_summary=expected_payload,
        )
        if rec.request_fingerprint != expected_fp:
            raise ConflictError(
                "Request payload materially changed; a new human approval is required."
            )

        if revalidate_fn is not None:
            await revalidate_fn(rec)

        await self._transition(
            record=rec,
            target=HITLApprovalStatus.EXECUTING,
            actor_id=None,
            actor_type="system",
            comment="Revalidation passed; starting execution.",
        )
        try:
            result_ref = await executor_fn(rec)
        except Exception as exc:
            rec.failure_category = type(exc).__name__
            await self._transition(
                record=rec,
                target=HITLApprovalStatus.EXECUTION_FAILED,
                actor_id=None,
                actor_type="system",
                comment=f"Execution failed: {exc}",
            )
            await self._commit()
            await self._safe_notify(event_type="execution_failed", approval=rec)
            raise

        rec.execution_result_ref = result_ref
        await self._transition(
            record=rec,
            target=HITLApprovalStatus.COMPLETED,
            actor_id=None,
            actor_type="system",
            comment=f"Execution completed (ref: {result_ref}).",
        )
        await self._commit()
        return ApprovalResponse.model_validate(rec)

    async def resume_workflow_by_thread(
        self,
        *,
        thread_id: str,
        executor_fn: Callable[[HITLApprovalRecord], Awaitable[str]],
        revalidate_fn: Callable[[HITLApprovalRecord], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Resume a paused LangGraph checkpoint across restarts."""
        rec = await self._repo.get_by_thread_id(thread_id, for_update=True)
        if rec is None:
            raise NotFoundError(f"No approval checkpoint found for thread '{thread_id}'.")

        if rec.status == HITLApprovalStatus.COMPLETED.value:
            return {
                "thread_id": thread_id,
                "status": rec.status,
                "execution_result_ref": rec.execution_result_ref,
                "checkpoint_state": rec.checkpoint_state,
                "already_resumed": True,
            }
        if rec.status in (
            HITLApprovalStatus.REJECTED.value,
            HITLApprovalStatus.CHANGES_REQUESTED.value,
            HITLApprovalStatus.EXPIRED.value,
            HITLApprovalStatus.CANCELLED.value,
        ):
            return {
                "thread_id": thread_id,
                "status": rec.status,
                "reviewer_comments": rec.reviewer_comments,
                "checkpoint_state": rec.checkpoint_state,
                "already_resumed": False,
            }
        if rec.status != HITLApprovalStatus.APPROVED.value:
            raise ConflictError(f"Workflow is still awaiting decision (status: {rec.status}).")

        res = await self.execute_approved(
            approval_id=rec.id,
            expected_payload=rec.payload_summary,
            executor_fn=executor_fn,
            revalidate_fn=revalidate_fn,
        )
        return {
            "thread_id": thread_id,
            "status": res.status.value,
            "execution_result_ref": res.execution_result_ref,
            "checkpoint_state": rec.checkpoint_state,
            "already_resumed": False,
        }
