"""Secure Order, Shipment, and Payment lookup tools with strict ownership checks."""

from __future__ import annotations

import uuid
from typing import Protocol

from app.core.exceptions import NotFoundError
from app.modules.orders.schemas import OrderListResponse, OrderResponse
from app.modules.orders.service import OrderService
from app.modules.payments.schemas import PaymentResponse
from app.modules.payments.service import PaymentService
from app.modules.shipping.schemas import (
    CustomerShipmentResponse,
    CustomerTrackingEventResponse,
)
from app.modules.shipping.service import ShippingService


class OrderToolsPort(Protocol):
    """Protocol for authenticated customer order, shipment, and payment lookups."""

    async def get_customer_orders(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> OrderListResponse: ...

    async def get_order_by_reference(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
    ) -> OrderResponse: ...

    async def get_shipment_details(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerShipmentResponse]: ...

    async def get_tracking_information(
        self,
        *,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerTrackingEventResponse]: ...

    async def get_payment_status(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaymentResponse]: ...


class BackendOrderTools:
    """Read-only order/shipment/payment tools backed by existing FastAPI services."""

    def __init__(
        self,
        *,
        order_service: OrderService,
        shipping_service: ShippingService | None = None,
        payment_service: PaymentService | None = None,
    ) -> None:
        self._orders = order_service
        self._shipping = shipping_service
        self._payments = payment_service

    async def get_customer_orders(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> OrderListResponse:
        return await self._orders.list_customer_orders(
            user_id=user_id,
            limit=min(max(limit, 1), 20),
            offset=0,
        )

    async def get_order_by_reference(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
    ) -> OrderResponse:
        cleaned = order_reference.strip().lstrip("#").upper()
        # Try UUID lookup first if valid UUID, always scoped to user_id
        try:
            order_uuid = uuid.UUID(cleaned)
            return await self._orders.get_customer_order(
                order_id=order_uuid,
                user_id=user_id,
            )
        except ValueError:
            pass

        orders_resp = await self._orders.list_customer_orders(
            user_id=user_id,
            limit=50,
            offset=0,
        )
        for order in orders_resp.items:
            if order.order_number.upper() == cleaned or (
                cleaned.isdigit() and order.order_number.upper().endswith(cleaned)
            ):
                if order.user_id != user_id:
                    raise NotFoundError("Order not found.")
                return order

        raise NotFoundError("Order not found.")

    async def get_shipment_details(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerShipmentResponse]:
        if self._shipping is None:
            return []
        return await self._shipping.list_customer_order_shipments(
            order_id=order_id,
            user_id=user_id,
        )

    async def get_tracking_information(
        self,
        *,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerTrackingEventResponse]:
        if self._shipping is None:
            return []
        return await self._shipping.get_customer_tracking(
            shipment_id=shipment_id,
            user_id=user_id,
        )

    async def get_payment_status(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaymentResponse]:
        if self._payments is None:
            return []
        return await self._payments.list_customer_order_payments(
            order_id=order_id,
            user_id=user_id,
        )
