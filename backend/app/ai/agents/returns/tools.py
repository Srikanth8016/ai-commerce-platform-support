"""Secure Return Agent tools backed by existing ReturnService and OrderService."""

from __future__ import annotations

import uuid
from typing import Protocol

from app.ai.agents.returns.schemas import (
    EligibleOrderItemSummary,
    ReturnEligibilityResult,
    ReturnPolicyInfo,
)
from app.core.exceptions import (
    AppError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.modules.orders.service import OrderService
from app.modules.returns.models import ReturnReason
from app.modules.returns.policy import (
    evaluate_item_return_eligibility,
    evaluate_order_return_eligibility,
)
from app.modules.returns.repository import ReturnRepository
from app.modules.returns.schemas import (
    ReturnItemCreateInput,
    ReturnListResponse,
    ReturnRequestCreate,
    ReturnRequestResponse,
)
from app.modules.returns.service import ReturnService
from app.modules.shipping.repository import ShippingRepository


class ReturnToolsPort(Protocol):
    """Protocol for Return Agent backend operations."""

    async def get_return_policy(self) -> ReturnPolicyInfo: ...

    async def check_return_eligibility(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
        return_reason: ReturnReason = ReturnReason.OTHER,
        order_item_id: uuid.UUID | None = None,
        quantity: int | None = None,
    ) -> ReturnEligibilityResult: ...

    async def submit_return_request(
        self,
        *,
        user_id: uuid.UUID,
        order_id: uuid.UUID,
        return_reason: ReturnReason,
        items: list[ReturnItemCreateInput],
        description: str | None = None,
        idempotency_key: str | None = None,
    ) -> ReturnRequestResponse: ...

    async def get_customer_returns(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> ReturnListResponse: ...

    async def get_return_by_reference(
        self,
        *,
        return_reference: str,
        user_id: uuid.UUID,
    ) -> ReturnRequestResponse: ...


class BackendReturnTools:
    """Return tools delegating strictly to ReturnService and OrderService."""

    def __init__(
        self,
        *,
        return_service: ReturnService,
        order_service: OrderService,
        return_repo: ReturnRepository,
        shipping_repo: ShippingRepository,
    ) -> None:
        self._returns = return_service
        self._orders = order_service
        self._return_repo = return_repo
        self._shipments = shipping_repo
        self._submitted_keys: dict[str, ReturnRequestResponse] = {}

    async def get_return_policy(self) -> ReturnPolicyInfo:
        policy = await self._return_repo.get_active_policy("default")
        if policy is None:
            raise ConflictError("No active return policy is configured.")
        partial_text = (
            "Partial returns are allowed."
            if policy.allow_partial_returns
            else "Only full-order returns are allowed."
        )
        return ReturnPolicyInfo(
            policy_name=policy.name,
            return_window_days=policy.return_window_days,
            allow_partial_returns=policy.allow_partial_returns,
            summary=(
                f"Items may be requested for return within {policy.return_window_days} "
                f"days of delivery. {partial_text}"
            ),
        )

    async def check_return_eligibility(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
        return_reason: ReturnReason = ReturnReason.OTHER,
        order_item_id: uuid.UUID | None = None,
        quantity: int | None = None,
    ) -> ReturnEligibilityResult:
        cleaned = order_reference.strip().lstrip("#").upper()
        orders = await self._orders.list_customer_orders(
            user_id=user_id, limit=50, offset=0
        )
        matched_order = next(
            (o for o in orders.items if o.order_number.upper() == cleaned),
            None,
        )
        if matched_order is None or matched_order.user_id != user_id:
            raise NotFoundError("Order not found.")

        policy = await self._return_repo.get_active_policy("default")
        if policy is None:
            raise ConflictError("No active return policy is configured.")

        shipments = await self._shipments.list_for_order(matched_order.id)
        delivered_ts = [s.delivered_at for s in shipments if s.delivered_at is not None]
        delivered_at = max(delivered_ts) if delivered_ts else None

        try:
            evaluate_order_return_eligibility(
                policy=policy,
                order=matched_order,  # type: ignore[arg-type]
                reason=return_reason,
                delivered_at=delivered_at,
                is_partial_return=False,
            )
        except AppError as exc:
            return ReturnEligibilityResult(
                eligible=False,
                order_id=matched_order.id,
                order_number=matched_order.order_number,
                reasons=[exc.message],
                next_steps="Contact human support if you believe this is an error.",
            )

        already_returned = await self._return_repo.get_returned_quantities_for_order(
            matched_order.id
        )
        eligible_items: list[EligibleOrderItemSummary] = []
        for item in matched_order.items:
            prev_qty = already_returned.get(item.id, 0)
            remaining = max(0, item.quantity - prev_qty)
            if remaining > 0:
                eligible_items.append(
                    EligibleOrderItemSummary(
                        order_item_id=item.id,
                        product_name=item.product_name_snapshot,
                        purchased_quantity=item.quantity,
                        already_returned_quantity=prev_qty,
                        remaining_quantity=remaining,
                    )
                )

        if order_item_id is not None:
            target = next(
                (i for i in matched_order.items if i.id == order_item_id),
                None,
            )
            if target is None:
                raise BadRequestError("Order item does not belong to this order.")
            req_qty = quantity or 1
            evaluate_item_return_eligibility(
                policy=policy,
                order_item=target,  # type: ignore[arg-type]
                product=None,
                category_slugs=None,
                requested_quantity=req_qty,
            )

        if not eligible_items:
            return ReturnEligibilityResult(
                eligible=False,
                order_id=matched_order.id,
                order_number=matched_order.order_number,
                reasons=["All items in this order have already been returned."],
                next_steps="Check your existing return requests for status updates.",
            )

        return ReturnEligibilityResult(
            eligible=True,
            order_id=matched_order.id,
            order_number=matched_order.order_number,
            reasons=["Order and items are within the active return policy."],
            eligible_items=eligible_items,
            next_steps="Provide a return reason to submit your return request.",
        )

    async def submit_return_request(
        self,
        *,
        user_id: uuid.UUID,
        order_id: uuid.UUID,
        return_reason: ReturnReason,
        items: list[ReturnItemCreateInput],
        description: str | None = None,
        idempotency_key: str | None = None,
    ) -> ReturnRequestResponse:
        if idempotency_key and idempotency_key in self._submitted_keys:
            return self._submitted_keys[idempotency_key]

        payload = ReturnRequestCreate(
            order_id=order_id,
            return_reason=return_reason,
            customer_description=description,
            items=items,
        )
        created = await self._returns.create_return_request(
            user_id=user_id,
            payload=payload,
        )
        if idempotency_key:
            self._submitted_keys[idempotency_key] = created
        return created

    async def get_customer_returns(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> ReturnListResponse:
        return await self._returns.list_customer_returns(
            user_id=user_id,
            limit=min(max(limit, 1), 20),
            offset=0,
        )

    async def get_return_by_reference(
        self,
        *,
        return_reference: str,
        user_id: uuid.UUID,
    ) -> ReturnRequestResponse:
        cleaned = return_reference.strip().upper()
        returns = await self._returns.list_customer_returns(
            user_id=user_id,
            limit=50,
            offset=0,
        )
        for ret in returns.items:
            if ret.return_number.upper() == cleaned and ret.user_id == user_id:
                return ret
        raise NotFoundError("Return request not found.")
