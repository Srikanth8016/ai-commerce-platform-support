"""Secure Refund Agent tools backed by OrderService, PaymentRepository, and RefundRepository."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol

from app.ai.agents.refund.schemas import (
    RefundApprovalRequestRecord,
    RefundEligibilityResult,
    RefundPolicyInfo,
)
from app.core.exceptions import AppError, NotFoundError
from app.modules.orders.service import OrderService
from app.modules.payments.models import PaymentStatus
from app.modules.payments.repository import PaymentRepository
from app.modules.refunds.calculator import ZERO, calculate_return_refund, quantize_money
from app.modules.refunds.repository import RefundRepository
from app.modules.refunds.schemas import RefundListResponse, RefundResponse
from app.modules.returns.models import ReturnStatus
from app.modules.returns.repository import ReturnRepository


class RefundToolsPort(Protocol):
    """Protocol for Refund Agent backend operations."""

    async def get_refund_policy(self) -> RefundPolicyInfo: ...

    async def check_refund_eligibility(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
        return_reference: str | None = None,
    ) -> RefundEligibilityResult: ...

    async def create_refund_approval_request(
        self,
        *,
        user_id: uuid.UUID,
        order_number: str,
        return_number: str | None,
        requested_amount: Decimal,
        currency: str,
        reason: str,
        idempotency_key: str | None = None,
    ) -> RefundApprovalRequestRecord: ...

    async def get_customer_refunds(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> RefundListResponse: ...

    async def get_refund_by_reference(
        self,
        *,
        refund_reference: str,
        user_id: uuid.UUID,
    ) -> RefundResponse: ...


class BackendRefundTools:
    """Refund tools delegating strictly to backend order, payment, return, and refund stores."""

    def __init__(
        self,
        *,
        order_service: OrderService,
        payment_repo: PaymentRepository,
        refund_repo: RefundRepository,
        return_repo: ReturnRepository,
    ) -> None:
        self._orders = order_service
        self._payments = payment_repo
        self._refunds = refund_repo
        self._returns = return_repo
        self._approval_cache: dict[str, RefundApprovalRequestRecord] = {}

    async def get_refund_policy(self) -> RefundPolicyInfo:
        policy = await self._returns.get_active_policy()
        if policy is None:
            return RefundPolicyInfo(
                policy_name="Default Refund Policy",
                return_window_days=30,
                refund_shipping_on_defective=False,
                requires_return_approval=True,
                summary=(
                    "Refunds require a captured payment and an approved return or "
                    "authorized order cancellation, and are subject to human review."
                ),
            )
        return RefundPolicyInfo(
            policy_name=policy.name,
            return_window_days=policy.return_window_days,
            refund_shipping_on_defective=policy.refund_shipping_on_defective,
            requires_return_approval=True,
            summary=(
                f"Refunds follow '{policy.name}' ({policy.return_window_days}-day return window). "
                "Return-based refunds require inspection approval ('approved_for_refund') before "
                "staff/provider execution."
            ),
        )

    async def check_refund_eligibility(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
        return_reference: str | None = None,
    ) -> RefundEligibilityResult:
        orders = await self._orders.list_customer_orders(user_id=user_id, limit=50, offset=0)
        matched_summary = next(
            (o for o in orders.items if o.order_number.upper() == order_reference.upper()),
            None,
        )
        if matched_summary is None:
            raise NotFoundError("Order not found.")

        order = matched_summary
        payments = await self._payments.list_for_order(order.id, user_id=user_id)
        captured = next(
            (
                p
                for p in payments
                if p.status
                in (
                    PaymentStatus.CAPTURED,
                    PaymentStatus.PARTIALLY_REFUNDED,
                    PaymentStatus.REFUNDED,
                )
            ),
            None,
        )
        if captured is None:
            return RefundEligibilityResult(
                eligible=False,
                order_id=order.id,
                order_number=order.order_number,
                payment_status=order.payment_status,
                currency=order.currency,
                requires_human_approval=False,
                reasons=["No captured payment was found for this order."],
                next_steps="Only captured payments can be refunded.",
            )

        prior_refunded = quantize_money(captured.refunded_amount)
        remaining = quantize_money(captured.amount - prior_refunded)
        if remaining <= ZERO:
            return RefundEligibilityResult(
                eligible=False,
                order_id=order.id,
                order_number=order.order_number,
                payment_status=captured.status,
                previously_refunded_amount=prior_refunded,
                remaining_refundable_balance=ZERO,
                currency=captured.currency,
                requires_human_approval=False,
                reasons=["This payment has already been fully refunded."],
                next_steps="Check your refund history for settlement details.",
            )

        # Check associated returns for the order
        returns, _ = await self._returns.list_for_user(user_id, limit=50, offset=0)
        order_returns = [r for r in returns if r.order_id == order.id]
        matched_ret = None
        if return_reference:
            matched_ret = next(
                (r for r in order_returns if r.return_number.upper() == return_reference.upper()),
                None,
            )
        elif order_returns:
            matched_ret = order_returns[0]

        if matched_ret is None:
            if order.status == "cancelled":
                return RefundEligibilityResult(
                    eligible=True,
                    order_id=order.id,
                    order_number=order.order_number,
                    payment_status=captured.status,
                    refundable_amount=remaining,
                    previously_refunded_amount=prior_refunded,
                    remaining_refundable_balance=remaining,
                    currency=captured.currency,
                    requires_human_approval=True,
                    reasons=[],
                    next_steps=(
                        "Order is cancelled with a refundable balance. Human supervisor "
                        "approval is required before issuing a refund."
                    ),
                )
            return RefundEligibilityResult(
                eligible=False,
                order_id=order.id,
                order_number=order.order_number,
                payment_status=captured.status,
                previously_refunded_amount=prior_refunded,
                remaining_refundable_balance=remaining,
                currency=captured.currency,
                requires_human_approval=False,
                reasons=[
                    "An approved return request or cancelled order is required before refunding."
                ],
                next_steps="Submit or check a return request first.",
            )

        if matched_ret.status != ReturnStatus.APPROVED_FOR_REFUND.value:
            return RefundEligibilityResult(
                eligible=False,
                order_id=order.id,
                order_number=order.order_number,
                payment_status=captured.status,
                return_number=matched_ret.return_number,
                return_status=matched_ret.status,
                previously_refunded_amount=prior_refunded,
                remaining_refundable_balance=remaining,
                currency=captured.currency,
                requires_human_approval=False,
                reasons=[
                    f"Return {matched_ret.return_number} is in '{matched_ret.status}' status "
                    "(must be 'approved_for_refund')."
                ],
                next_steps="Wait for return inspection approval before requesting a refund.",
            )

        policy = await self._returns.get_active_policy()
        try:
            calc = calculate_return_refund(
                order=order,  # type: ignore[arg-type]
                payment=captured,
                return_request=matched_ret,
                prior_refunded_amount=prior_refunded,
                policy=policy,
            )
        except AppError as exc:
            return RefundEligibilityResult(
                eligible=False,
                order_id=order.id,
                order_number=order.order_number,
                payment_status=captured.status,
                return_number=matched_ret.return_number,
                return_status=matched_ret.status,
                previously_refunded_amount=prior_refunded,
                remaining_refundable_balance=remaining,
                currency=captured.currency,
                requires_human_approval=False,
                reasons=[exc.message],
                next_steps="Contact human support for a manual refund review.",
            )

        return RefundEligibilityResult(
            eligible=True,
            order_id=order.id,
            order_number=order.order_number,
            payment_status=captured.status,
            return_number=matched_ret.return_number,
            return_status=matched_ret.status,
            refundable_amount=calc.refundable_amount,
            previously_refunded_amount=prior_refunded,
            remaining_refundable_balance=calc.remaining_payment_balance,
            currency=calc.currency,
            requires_human_approval=True,
            reasons=[],
            next_steps=(
                f"Backend-calculated refundable amount is {calc.refundable_amount} "
                f"{calc.currency}. Human supervisor approval is required to execute the refund."
            ),
        )

    async def create_refund_approval_request(
        self,
        *,
        user_id: uuid.UUID,
        order_number: str,
        return_number: str | None,
        requested_amount: Decimal,
        currency: str,
        reason: str,
        idempotency_key: str | None = None,
    ) -> RefundApprovalRequestRecord:
        del user_id
        if idempotency_key and idempotency_key in self._approval_cache:
            return self._approval_cache[idempotency_key]
        record = RefundApprovalRequestRecord(
            approval_reference=f"apr-rfd-{uuid.uuid4().hex[:8]}",
            order_number=order_number,
            return_number=return_number,
            requested_amount=quantize_money(requested_amount),
            currency=currency,
            reason=reason,
            status="pending_approval",
            created_at=datetime.now(UTC),
        )
        if idempotency_key:
            self._approval_cache[idempotency_key] = record
        return record

    async def get_customer_refunds(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> RefundListResponse:
        items, total = await self._refunds.list_for_user(user_id, limit=limit, offset=0)
        return RefundListResponse(
            items=[RefundResponse.model_validate(r) for r in items],
            total=total,
            limit=limit,
            offset=0,
        )

    async def get_refund_by_reference(
        self,
        *,
        refund_reference: str,
        user_id: uuid.UUID,
    ) -> RefundResponse:
        items, _ = await self._refunds.list_for_user(user_id, limit=50, offset=0)
        matched = next(
            (r for r in items if r.refund_number.upper() == refund_reference.upper()),
            None,
        )
        if matched is None:
            raise NotFoundError("Refund record not found.")
        return RefundResponse.model_validate(matched)
