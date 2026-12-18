"""Isolated unit tests for Phase 8.9 Production HITL & Approval Workflow."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from app.ai.approvals import (
    ApprovalCreateRequest,
    ApprovalPolicyConfig,
    ApprovalPolicyEngine,
    HITLApprovalHistoryRecord,
    HITLApprovalRecord,
    HITLApprovalService,
    HITLApprovalStatus,
)
from app.core.exceptions import ConflictError, ForbiddenError


class _InMemoryApprovalRepo:
    def __init__(self) -> None:
        self.records: dict[uuid.UUID, HITLApprovalRecord] = {}
        self.history: list[HITLApprovalHistoryRecord] = []

    async def add_approval(self, record: HITLApprovalRecord) -> HITLApprovalRecord:
        self.records[record.id] = record
        return record

    async def add_history(
        self, entry: HITLApprovalHistoryRecord
    ) -> HITLApprovalHistoryRecord:
        now = datetime.now(UTC)
        entry.created_at = now
        entry.updated_at = now
        self.history.append(entry)
        return entry

    async def get_by_id(
        self, approval_id: uuid.UUID, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        del for_update
        return self.records.get(approval_id)

    async def get_by_request_id(
        self, request_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        del for_update
        return next(
            (r for r in self.records.values() if r.request_id == request_id),
            None,
        )

    async def get_by_thread_id(
        self, thread_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        del for_update
        matches = [r for r in self.records.values() if r.thread_id == thread_id]
        return matches[-1] if matches else None

    async def list_approvals(
        self,
        *,
        status: HITLApprovalStatus | None = None,
        operation_type: str | None = None,
        assigned_reviewer_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[HITLApprovalRecord], int]:
        items = [
            r
            for r in self.records.values()
            if (status is None or r.status == status.value)
            and (operation_type is None or r.operation_type == operation_type)
            and (
                assigned_reviewer_id is None
                or r.assigned_reviewer_id == assigned_reviewer_id
            )
        ]
        return items[offset : offset + limit], len(items)

    async def list_history(
        self, approval_id: uuid.UUID
    ) -> list[HITLApprovalHistoryRecord]:
        return [h for h in self.history if h.approval_id == approval_id]

    async def save(self, record: HITLApprovalRecord) -> HITLApprovalRecord:
        record.updated_at = datetime.now(UTC)
        self.records[record.id] = record
        return record


class _BrokenNotifier:
    async def notify(self, **kwargs: Any) -> None:
        del kwargs
        raise RuntimeError("SMTP server unavailable")


def test_risk_and_configurable_approval_policy_engine() -> None:
    engine = ApprovalPolicyEngine(
        ApprovalPolicyConfig(high_value_refund_threshold=Decimal("250.00"))
    )
    assert engine.evaluate(operation_type="product_lookup").requires_approval is False
    assert engine.evaluate(operation_type="cart_update").requires_approval is False

    ret_exc = engine.evaluate(operation_type="return_request", is_exception=True)
    assert ret_exc.requires_approval is True
    assert ret_exc.required_permission == "returns:approve"

    low_rfd = engine.evaluate(
        operation_type="refund_execution", amount=Decimal("50.00")
    )
    assert low_rfd.requires_approval is True
    assert low_rfd.required_levels == 1

    high_rfd = engine.evaluate(
        operation_type="refund_execution", amount=Decimal("500.00")
    )
    assert high_rfd.required_levels == 2


async def test_hitl_lifecycle_revalidation_idempotency_and_tampering() -> None:
    repo = _InMemoryApprovalRepo()
    svc = HITLApprovalService(
        repository=repo,
        notifier=_BrokenNotifier(),  # Notification failure must not lose approval
    )
    requester_id = uuid.uuid4()
    reviewer_id = uuid.uuid4()
    customer_id = uuid.uuid4()

    req = ApprovalCreateRequest(
        request_id="req-rfd-001",
        operation_type="refund_execution",
        requested_action="issue_refund",
        requesting_agent="refund-agent",
        requesting_user_id=requester_id,
        customer_id=customer_id,
        related_entity_type="order",
        related_entity_ref="ORD-2026-2001",
        payload_summary={"order_number": "ORD-2026-2001", "amount": "49.50"},
        amount=Decimal("49.50"),
        thread_id="thread-rfd-1",
        checkpoint_state={"step": "awaiting_approval"},
    )
    created, is_new = await svc.create_approval_request(req)
    assert is_new is True
    assert created.status == HITLApprovalStatus.PENDING

    # Idempotent duplicate create returns existing
    dup, is_new2 = await svc.create_approval_request(req)
    assert is_new2 is False
    assert dup.id == created.id

    # Assign reviewer
    assigned = await svc.assign_reviewer(
        approval_id=created.id,
        reviewer_id=reviewer_id,
        actor_id=reviewer_id,
    )
    assert assigned.status == HITLApprovalStatus.ASSIGNED

    # Self-approval prohibited
    with pytest.raises(ForbiddenError):
        await svc.decide(
            approval_id=created.id,
            decision=HITLApprovalStatus.APPROVED,
            reviewer_id=requester_id,
            comment="Trying self-approval",
            is_human_authorized=True,
        )

    # Non-human / LLM decision prohibited
    with pytest.raises(ForbiddenError):
        await svc.decide(
            approval_id=created.id,
            decision=HITLApprovalStatus.APPROVED,
            reviewer_id=reviewer_id,
            comment="LLM auto-approve",
            is_human_authorized=False,
        )

    # Authorized human approves
    approved = await svc.decide(
        approval_id=created.id,
        decision=HITLApprovalStatus.APPROVED,
        reviewer_id=reviewer_id,
        comment="Verified return inspection.",
        is_human_authorized=True,
    )
    assert approved.status == HITLApprovalStatus.APPROVED

    # Duplicate decision rejected
    with pytest.raises(ConflictError):
        await svc.decide(
            approval_id=created.id,
            decision=HITLApprovalStatus.REJECTED,
            reviewer_id=reviewer_id,
            comment="Duplicate decision",
            is_human_authorized=True,
        )

    # Payload tampering rejected
    exec_calls = 0

    async def _executor(rec: HITLApprovalRecord) -> str:
        nonlocal exec_calls
        del rec
        exec_calls += 1
        return "RFD-2026-0001"

    with pytest.raises(ConflictError):
        await svc.execute_approved(
            approval_id=created.id,
            expected_payload={"order_number": "ORD-2026-2001", "amount": "999.00"},
            executor_fn=_executor,
        )
    assert exec_calls == 0

    # Resume workflow across simulated restart using persistent checkpoint
    svc_restarted = HITLApprovalService(repository=repo)
    resumed = await svc_restarted.resume_workflow_by_thread(
        thread_id="thread-rfd-1",
        executor_fn=_executor,
    )
    assert resumed["status"] == HITLApprovalStatus.COMPLETED.value
    assert resumed["execution_result_ref"] == "RFD-2026-0001"
    assert exec_calls == 1

    # Second resume is idempotent and does NOT re-execute
    resumed_again = await svc_restarted.resume_workflow_by_thread(
        thread_id="thread-rfd-1",
        executor_fn=_executor,
    )
    assert resumed_again["already_resumed"] is True
    assert exec_calls == 1

    history = await svc.get_history(created.id)
    assert len(history) >= 4


async def test_rejection_changes_requested_expiration_and_revalidation() -> None:
    repo = _InMemoryApprovalRepo()
    svc = HITLApprovalService(repository=repo)
    reviewer_id = uuid.uuid4()

    # 1. Rejection prevents execution
    r1, _ = await svc.create_approval_request(
        ApprovalCreateRequest(
            request_id="req-rej-1",
            operation_type="return_exception",
            requested_action="override_return_window",
            requesting_agent="return-agent",
            payload_summary={"order": "ORD-1"},
            is_exception=True,
            thread_id="thread-rej-1",
        )
    )
    await svc.decide(
        approval_id=r1.id,
        decision=HITLApprovalStatus.REJECTED,
        reviewer_id=reviewer_id,
        comment="Outside 60-day grace limit.",
    )
    with pytest.raises(ForbiddenError):
        await svc.execute_approved(
            approval_id=r1.id,
            expected_payload={"order": "ORD-1"},
            executor_fn=lambda _: pytest.fail("Should not execute rejected approval"),  # type: ignore[arg-type]
        )

    # 2. Request changes returns workflow cleanly
    r2, _ = await svc.create_approval_request(
        ApprovalCreateRequest(
            request_id="req-chg-1",
            operation_type="refund_request",
            requested_action="review_refund",
            requesting_agent="refund-agent",
            payload_summary={"order": "ORD-2"},
            thread_id="thread-chg-1",
        )
    )
    chg = await svc.decide(
        approval_id=r2.id,
        decision=HITLApprovalStatus.CHANGES_REQUESTED,
        reviewer_id=reviewer_id,
        comment="Attach warehouse inspection photo.",
    )
    assert chg.status == HITLApprovalStatus.CHANGES_REQUESTED

    # 3. Expiration prevents decision & execution
    r3, _ = await svc.create_approval_request(
        ApprovalCreateRequest(
            request_id="req-exp-1",
            operation_type="refund_execution",
            requested_action="issue_refund",
            requesting_agent="refund-agent",
            payload_summary={"order": "ORD-3"},
        )
    )
    repo.records[r3.id].expires_at = datetime.now(UTC) - timedelta(minutes=5)
    with pytest.raises(ConflictError):
        await svc.decide(
            approval_id=r3.id,
            decision=HITLApprovalStatus.APPROVED,
            reviewer_id=reviewer_id,
            comment="Late approval",
        )
    assert repo.records[r3.id].status == HITLApprovalStatus.EXPIRED.value
