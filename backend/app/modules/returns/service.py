"""Business logic for customer return requests, approvals, inspection, and restocking."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.schemas import StockReceiveRequest
from app.modules.inventory.services import InventoryService
from app.modules.orders.repository import OrderRepository
from app.modules.returns.models import (
    ReturnItem,
    ReturnRequest,
    ReturnStatus,
    ReturnStatusHistory,
)
from app.modules.returns.policy import (
    evaluate_item_return_eligibility,
    evaluate_order_return_eligibility,
)
from app.modules.returns.repository import ReturnRepository
from app.modules.returns.schemas import (
    ReturnApproveRequest,
    ReturnCancelRequest,
    ReturnCompleteRequest,
    ReturnInspectRequest,
    ReturnListResponse,
    ReturnReceiveRequest,
    ReturnRejectRequest,
    ReturnRequestCreate,
    ReturnRequestResponse,
    ReturnStatusHistoryResponse,
)
from app.modules.returns.transitions import (
    CUSTOMER_CANCELLABLE_RETURN_STATUSES,
    RESTOCKABLE_CONDITIONS,
    parse_return_status,
    validate_return_transition,
)
from app.modules.shipping.repository import ShippingRepository

logger = get_logger(__name__)


def generate_return_number() -> str:
    """Generate a unique human-readable return identifier."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    return f"RET-{date_part}-{secrets.token_hex(4).upper()}"


class ReturnService:
    """Orchestrates return eligibility, approval, receipt, inspection, and restocking."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._returns = ReturnRepository(session)
        self._orders = OrderRepository(session)
        self._shipments = ShippingRepository(session)
        self._inventory_repo = InventoryRepository(session)
        self._inventory_service = InventoryService(session)

    async def create_return_request(
        self,
        *,
        user_id: uuid.UUID,
        payload: ReturnRequestCreate,
    ) -> ReturnRequestResponse:
        """Create a customer return request after locking the order and validating policy."""
        order = await self._orders.get_by_id_for_user(
            payload.order_id,
            user_id,
            for_update=True,
        )
        if order is None:
            raise NotFoundError("Order not found.")

        policy = await self._returns.get_active_policy("default")
        if policy is None:
            raise ConflictError("No active return policy is configured.")

        shipments = await self._shipments.list_for_order(order.id)
        delivered_timestamps = [
            s.delivered_at for s in shipments if s.delivered_at is not None
        ]
        delivered_at = max(delivered_timestamps) if delivered_timestamps else None

        order_items_by_id = {item.id: item for item in order.items}
        total_ordered_units = sum(item.quantity for item in order.items)
        requested_units = sum(item.quantity for item in payload.items)
        is_partial = requested_units < total_ordered_units

        evaluate_order_return_eligibility(
            policy=policy,
            order=order,
            reason=payload.return_reason,
            delivered_at=delivered_at,
            is_partial_return=is_partial,
        )

        product_ids = [
            item.product_id for item in order.items if item.product_id is not None
        ]
        products_by_id, slugs_by_product = await self._returns.get_products_with_categories(
            product_ids
        )
        already_returned = await self._returns.get_returned_quantities_for_order(order.id)

        seen_items: set[uuid.UUID] = set()
        return_items: list[ReturnItem] = []
        for req_item in payload.items:
            if req_item.order_item_id in seen_items:
                raise BadRequestError("Duplicate order_item_id in return request.")
            seen_items.add(req_item.order_item_id)

            order_item = order_items_by_id.get(req_item.order_item_id)
            if order_item is None:
                raise BadRequestError(
                    f"Order item '{req_item.order_item_id}' does not belong to this order."
                )

            used = already_returned.get(order_item.id, 0)
            remaining = order_item.quantity - used
            if req_item.quantity > remaining:
                raise ConflictError(
                    f"Requested return quantity ({req_item.quantity}) exceeds remaining "
                    f"eligible quantity ({remaining}) for item "
                    f"'{order_item.product_name_snapshot}'."
                )

            product = (
                products_by_id.get(order_item.product_id)
                if order_item.product_id is not None
                else None
            )
            cat_slugs = (
                slugs_by_product.get(order_item.product_id, set())
                if order_item.product_id is not None
                else set()
            )
            evaluate_item_return_eligibility(
                policy=policy,
                order_item=order_item,
                product=product,
                requested_quantity=req_item.quantity,
                category_slugs=cat_slugs,
            )

            return_items.append(
                ReturnItem(
                    order_item_id=order_item.id,
                    quantity_requested=req_item.quantity,
                )
            )

        now = datetime.now(UTC)
        ret = ReturnRequest(
            return_number=generate_return_number(),
            order_id=order.id,
            user_id=user_id,
            status=ReturnStatus.REQUESTED,
            return_reason=payload.return_reason.value,
            customer_description=payload.customer_description,
            requested_at=now,
            items=return_items,
            status_history=[
                ReturnStatusHistory(
                    previous_status=None,
                    new_status=ReturnStatus.REQUESTED,
                    reason=payload.return_reason.value,
                    notes=payload.customer_description,
                    changed_by=user_id,
                )
            ],
        )

        await self._returns.add_return_request(ret)
        await self._session.commit()
        created = await self._returns.get_by_id(ret.id)
        if created is None:
            raise NotFoundError("Return request not found after creation.")
        logger.info(
            "returns.requested",
            return_id=str(created.id),
            return_number=created.return_number,
            order_id=str(order.id),
        )
        return ReturnRequestResponse.model_validate(created)

    async def cancel_customer_return(
        self,
        *,
        return_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: ReturnCancelRequest,
    ) -> ReturnRequestResponse:
        """Cancel a customer's return request while still eligible."""
        ret = await self._returns.get_by_id_for_user(return_id, user_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        current = parse_return_status(ret.status)
        if current not in CUSTOMER_CANCELLABLE_RETURN_STATUSES:
            raise ConflictError(
                f"Return requests in '{current.value}' status cannot be cancelled by customer."
            )

        validate_return_transition(current, ReturnStatus.CANCELLED)
        ret.status = ReturnStatus.CANCELLED
        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=current.value,
                new_status=ReturnStatus.CANCELLED,
                reason=payload.reason or "Cancelled by customer",
                changed_by=user_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after cancellation.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def approve_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReturnApproveRequest,
    ) -> ReturnRequestResponse:
        """Approve a requested return and optionally attach return shipment tracking."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        validate_return_transition(ret.status, ReturnStatus.APPROVED)
        prev_status = ret.status
        overrides = (
            {i.order_item_id: i.quantity_approved for i in payload.items}
            if payload.items
            else {}
        )

        for item in ret.items:
            approved_qty = overrides.get(item.order_item_id, item.quantity_requested)
            if approved_qty > item.quantity_requested:
                raise BadRequestError(
                    f"Approved quantity ({approved_qty}) cannot exceed requested "
                    f"quantity ({item.quantity_requested})."
                )
            item.quantity_approved = approved_qty

        now = datetime.now(UTC)
        ret.status = ReturnStatus.APPROVED
        ret.approved_at = now
        if payload.return_carrier_code is not None:
            ret.return_carrier_code = payload.return_carrier_code.strip().lower()
        if payload.return_tracking_number is not None:
            ret.return_tracking_number = payload.return_tracking_number.strip()
        if payload.return_shipment_reference is not None:
            ret.return_shipment_reference = payload.return_shipment_reference.strip()

        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=prev_status,
                new_status=ReturnStatus.APPROVED,
                reason="Return approved",
                notes=payload.notes,
                changed_by=actor_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after approval.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def reject_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReturnRejectRequest,
    ) -> ReturnRequestResponse:
        """Reject a return request with a mandatory rejection reason."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        validate_return_transition(ret.status, ReturnStatus.REJECTED)
        prev_status = ret.status
        ret.status = ReturnStatus.REJECTED
        ret.rejected_at = datetime.now(UTC)
        ret.rejection_reason = payload.rejection_reason.strip()

        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=prev_status,
                new_status=ReturnStatus.REJECTED,
                reason=ret.rejection_reason,
                notes=payload.notes,
                changed_by=actor_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after rejection.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def receive_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReturnReceiveRequest,
    ) -> ReturnRequestResponse:
        """Mark approved/in-transit return items as physically received at warehouse."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        validate_return_transition(ret.status, ReturnStatus.RECEIVED)
        prev_status = ret.status
        overrides = (
            {i.order_item_id: i.quantity_received for i in payload.items}
            if payload.items
            else {}
        )

        for item in ret.items:
            recv_qty = overrides.get(item.order_item_id, item.quantity_approved)
            if recv_qty > item.quantity_approved:
                raise BadRequestError(
                    f"Received quantity ({recv_qty}) cannot exceed approved "
                    f"quantity ({item.quantity_approved})."
                )
            item.quantity_received = recv_qty

        ret.status = ReturnStatus.RECEIVED
        ret.received_at = datetime.now(UTC)
        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=prev_status,
                new_status=ReturnStatus.RECEIVED,
                reason="Physical return received at warehouse",
                notes=payload.notes,
                changed_by=actor_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after receipt.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def inspect_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReturnInspectRequest,
    ) -> ReturnRequestResponse:
        """Inspect received return items and restock only sellable accepted quantities."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        current = parse_return_status(ret.status)
        if current == ReturnStatus.RECEIVED:
            validate_return_transition(current, ReturnStatus.INSPECTING)
            await self._returns.add_status_history(
                ReturnStatusHistory(
                    return_request_id=ret.id,
                    previous_status=current.value,
                    new_status=ReturnStatus.INSPECTING,
                    reason="Inspection started",
                    changed_by=actor_id,
                )
            )
            ret.status = ReturnStatus.INSPECTING
        elif current != ReturnStatus.INSPECTING:
            raise ConflictError(
                f"Return in '{current.value}' status cannot be inspected."
            )

        items_by_order_item_id = {item.order_item_id: item for item in ret.items}
        order = await self._orders.get_by_id(ret.order_id)
        order_items_by_id = {oi.id: oi for oi in order.items} if order is not None else {}

        total_accepted = 0
        for insp in payload.items:
            ret_item = items_by_order_item_id.get(insp.order_item_id)
            if ret_item is None:
                raise BadRequestError(
                    f"Order item '{insp.order_item_id}' is not part of this return."
                )
            if insp.quantity_accepted + insp.quantity_rejected > ret_item.quantity_received:
                raise BadRequestError(
                    "Accepted + rejected quantities cannot exceed received quantity."
                )
            if insp.quantity_accepted > ret_item.quantity_approved:
                raise BadRequestError(
                    "Accepted quantity cannot exceed approved quantity."
                )

            ret_item.quantity_accepted = insp.quantity_accepted
            ret_item.quantity_rejected = insp.quantity_rejected
            ret_item.condition = insp.condition.value
            ret_item.inspection_notes = insp.inspection_notes
            total_accepted += insp.quantity_accepted

            if (
                insp.condition in RESTOCKABLE_CONDITIONS
                and insp.quantity_accepted > ret_item.quantity_restocked
            ):
                to_restock = insp.quantity_accepted - ret_item.quantity_restocked
                order_item = order_items_by_id.get(ret_item.order_item_id)
                if order_item is not None and order_item.product_id is not None:
                    inventories = await self._inventory_repo.get_by_product(
                        order_item.product_id,
                        variant_id=order_item.variant_id,
                    )
                    if order_item.variant_id is None:
                        inventories = [inv for inv in inventories if inv.variant_id is None]
                    if inventories:
                        await self._inventory_service.receive_stock(
                            inventories[0].id,
                            StockReceiveRequest(
                                quantity=to_restock,
                                reference_type="return",
                                reference_id=str(ret.id),
                                idempotency_key=f"return:{ret.id}:item:{ret_item.id}:restock",
                                reason=f"Restocked sellable return {ret.return_number}",
                                notes=insp.inspection_notes,
                            ),
                            actor_id=actor_id,
                        )
                        ret_item.quantity_restocked += to_restock

        target_status = (
            ReturnStatus.APPROVED_FOR_REFUND if total_accepted > 0 else ReturnStatus.REJECTED
        )
        validate_return_transition(ret.status, target_status)
        prev = ret.status
        ret.status = target_status
        ret.inspected_at = datetime.now(UTC)
        if target_status == ReturnStatus.REJECTED:
            ret.rejected_at = ret.inspected_at
            ret.rejection_reason = "All returned items failed inspection."

        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=prev,
                new_status=target_status.value,
                reason="Inspection completed",
                notes=payload.notes,
                changed_by=actor_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after inspection.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def complete_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReturnCompleteRequest,
    ) -> ReturnRequestResponse:
        """Complete return processing after refund or partial completion."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        validate_return_transition(ret.status, ReturnStatus.COMPLETED)
        prev = ret.status
        ret.status = ReturnStatus.COMPLETED
        ret.completed_at = datetime.now(UTC)
        await self._returns.add_status_history(
            ReturnStatusHistory(
                return_request_id=ret.id,
                previous_status=prev,
                new_status=ReturnStatus.COMPLETED,
                reason="Return processing completed",
                notes=payload.notes,
                changed_by=actor_id,
            )
        )
        await self._returns.save(ret)
        await self._session.commit()
        reloaded = await self._returns.get_by_id(ret.id)
        if reloaded is None:
            raise NotFoundError("Return request not found after completion.")
        return ReturnRequestResponse.model_validate(reloaded)

    async def list_customer_returns(
        self,
        *,
        user_id: uuid.UUID,
        status: ReturnStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ReturnListResponse:
        """List paginated return requests owned by a customer."""
        items, total = await self._returns.list_for_user(
            user_id,
            status=status.value if status is not None else None,
            limit=limit,
            offset=offset,
        )
        return ReturnListResponse(
            items=[ReturnRequestResponse.model_validate(r) for r in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_customer_return(
        self,
        *,
        return_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ReturnRequestResponse:
        """Retrieve a return request owned by the authenticated customer."""
        ret = await self._returns.get_by_id_for_user(return_id, user_id)
        if ret is None:
            raise NotFoundError("Return request not found.")
        return ReturnRequestResponse.model_validate(ret)

    async def get_customer_return_history(
        self,
        *,
        return_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[ReturnStatusHistoryResponse]:
        """Retrieve append-only status history for a customer's return request."""
        ret = await self._returns.get_by_id_for_user(return_id, user_id)
        if ret is None:
            raise NotFoundError("Return request not found.")
        return [ReturnStatusHistoryResponse.model_validate(h) for h in ret.status_history]

    async def list_admin_returns(
        self,
        *,
        order_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        status: ReturnStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ReturnListResponse:
        """List paginated return requests for authorized staff."""
        items, total = await self._returns.list_admin(
            order_id=order_id,
            user_id=user_id,
            status=status.value if status is not None else None,
            limit=limit,
            offset=offset,
        )
        return ReturnListResponse(
            items=[ReturnRequestResponse.model_validate(r) for r in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_admin_return(self, *, return_id: uuid.UUID) -> ReturnRequestResponse:
        """Fetch full return request details for authorized staff."""
        ret = await self._returns.get_by_id(return_id)
        if ret is None:
            raise NotFoundError("Return request not found.")
        return ReturnRequestResponse.model_validate(ret)

    async def expire_stale_returns(
        self,
        *,
        stale_days: int = 14,
        batch_size: int = 100,
    ) -> int:
        """Cancel stale requested/approved return requests beyond stale_days."""
        cutoff = datetime.now(UTC) - timedelta(days=stale_days)
        stale = await self._returns.list_stale_requested_returns(cutoff, limit=batch_size)
        if not stale:
            return 0
        for ret in stale:
            prev = ret.status
            ret.status = ReturnStatus.CANCELLED
            await self._returns.add_status_history(
                ReturnStatusHistory(
                    return_request_id=ret.id,
                    previous_status=prev,
                    new_status=ReturnStatus.CANCELLED,
                    reason="Return request expired automatically",
                    changed_by=None,
                )
            )
            await self._returns.save(ret)
        await self._session.commit()
        return len(stale)
