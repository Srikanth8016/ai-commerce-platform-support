"""Isolated unit tests for Phase 7.6 Order Agent."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from app.ai.agents.base import (
    SpecializedAgentHandlerRegistry,
    SpecializedAgentRequest,
)
from app.ai.agents.order import OrderAgent, register_order_agent
from app.ai.agents.registry import AgentRegistry
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import NotFoundError
from app.modules.orders.models import FulfillmentStatus, OrderStatus, PaymentStatus
from app.modules.orders.schemas import OrderListResponse, OrderResponse
from app.modules.payments.models import PaymentStatus as GatewayPaymentStatus
from app.modules.payments.schemas import PaymentResponse
from app.modules.shipping.models import ShipmentStatus, TrackingEventSource
from app.modules.shipping.schemas import (
    CustomerShipmentResponse,
    CustomerTrackingEventResponse,
)


def _make_order(
    *,
    order_id: uuid.UUID | None = None,
    user_id: uuid.UUID,
    order_number: str = "ORD-1025",
    status: OrderStatus = OrderStatus.SHIPPED,
    payment_status: PaymentStatus = PaymentStatus.PAID,
    fulfillment_status: FulfillmentStatus = FulfillmentStatus.FULFILLED,
) -> OrderResponse:
    now = datetime.now(UTC)
    return OrderResponse(
        id=order_id or uuid.uuid4(),
        order_number=order_number,
        user_id=user_id,
        status=status,
        payment_status=payment_status,
        fulfillment_status=fulfillment_status,
        currency="USD",
        subtotal=Decimal("100.00"),
        discount_amount=Decimal("0.00"),
        tax_amount=Decimal("10.00"),
        shipping_amount=Decimal("5.00"),
        total_amount=Decimal("115.00"),
        shipping_address_snapshot={"city": "Seattle", "country": "US"},
        billing_address_snapshot={"city": "Seattle", "country": "US"},
        shipping_method="standard",
        refund_required=False,
        customer_notes=None,
        cancelled_reason=None,
        confirmed_at=now,
        cancelled_at=None,
        created_at=now,
        updated_at=now,
        items=[],
        status_history=[],
    )


class _FakeOrderTools:
    def __init__(
        self,
        orders: list[OrderResponse],
        *,
        shipments: dict[uuid.UUID, list[CustomerShipmentResponse]] | None = None,
        tracking: dict[uuid.UUID, list[CustomerTrackingEventResponse]] | None = None,
        payments: dict[uuid.UUID, list[PaymentResponse]] | None = None,
        fail_shipment: bool = False,
        fail_payment: bool = False,
    ) -> None:
        self._orders = orders
        self._shipments = shipments or {}
        self._tracking = tracking or {}
        self._payments = payments or {}
        self._fail_shipment = fail_shipment
        self._fail_payment = fail_payment

    async def get_customer_orders(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> OrderListResponse:
        owned = [o for o in self._orders if o.user_id == user_id]
        return OrderListResponse(
            items=owned[:limit],
            total=len(owned),
            limit=limit,
            offset=0,
        )

    async def get_order_by_reference(
        self,
        *,
        order_reference: str,
        user_id: uuid.UUID,
    ) -> OrderResponse:
        cleaned = order_reference.strip().lstrip("#").upper()
        for o in self._orders:
            if o.user_id == user_id and o.order_number.upper() == cleaned:
                return o
        raise NotFoundError("Order not found.")

    async def get_shipment_details(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerShipmentResponse]:
        if self._fail_shipment:
            raise RuntimeError("Carrier tracking timeout")
        return self._shipments.get(order_id, [])

    async def get_tracking_information(
        self,
        *,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerTrackingEventResponse]:
        if self._fail_shipment:
            raise RuntimeError("Carrier tracking timeout")
        return self._tracking.get(shipment_id, [])

    async def get_payment_status(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaymentResponse]:
        if self._fail_payment:
            raise RuntimeError("Payment gateway unavailable")
        return self._payments.get(order_id, [])


async def test_order_agent_valid_shipment_and_payment() -> None:
    uid = uuid.uuid4()
    oid = uuid.uuid4()
    sid = uuid.uuid4()
    now = datetime.now(UTC)

    order = _make_order(order_id=oid, user_id=uid, order_number="ORD-1025")
    shipment = CustomerShipmentResponse(
        id=sid,
        shipment_number="SHP-20261218-ABCD",
        order_id=oid,
        carrier_code="sandbox",
        tracking_number="TRK-999",
        tracking_url=None,
        shipping_method="standard",
        status=ShipmentStatus.IN_TRANSIT,
        shipped_at=now,
        delivered_at=None,
        cancelled_at=None,
        estimated_delivery_at=now,
        created_at=now,
        updated_at=now,
        items=[],
        tracking_events=[],
    )
    event = CustomerTrackingEventResponse(
        id=uuid.uuid4(),
        event_code="IN_TRANSIT",
        status=ShipmentStatus.IN_TRANSIT,
        description="Arrived at regional hub",
        location="Seattle, WA",
        event_timestamp=now,
        source=TrackingEventSource.INTERNAL,
    )
    payment = PaymentResponse(
        id=uuid.uuid4(),
        order_id=oid,
        user_id=uid,
        provider="sandbox",
        provider_payment_id="PAY-1",
        provider_order_id="PORD-1",
        amount=Decimal("115.00"),
        refunded_amount=Decimal("0.00"),
        currency="USD",
        status=GatewayPaymentStatus.CAPTURED,
        payment_method_type="card",
        client_token=None,
        failure_code=None,
        failure_message=None,
        authorized_at=now,
        captured_at=now,
        failed_at=None,
        created_at=now,
        updated_at=now,
        transactions=[],
    )

    agent = OrderAgent(
        tools=_FakeOrderTools(
            [order],
            shipments={oid: [shipment]},
            tracking={sid: [event]},
            payments={oid: [payment]},
        )
    )
    res = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e1",
            correlation_id="c1",
            conversation_id="conv-1",
            user_id=str(uid),
            user_message="What is the status of ORD-1025?",
            intent=CustomerIntent.ORDER_STATUS_INQUIRY,
        )
    )
    assert res.status == "completed"
    assert "ORD-1025" in res.response_text
    assert "TRK-999" in res.response_text
    assert "Arrived at regional hub" in res.response_text
    assert "captured" in res.response_text
    assert str(oid) in res.source_references


async def test_order_agent_ownership_and_missing_auth() -> None:
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    order = _make_order(user_id=owner_id, order_number="ORD-SECRET")
    agent = OrderAgent(tools=_FakeOrderTools([order]))

    # Different customer cannot view owner's order
    res_other = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e2",
            correlation_id="c2",
            conversation_id="conv-2",
            user_id=str(other_id),
            user_message="Check ORD-SECRET",
            intent=CustomerIntent.ORDER_STATUS_INQUIRY,
        )
    )
    assert "No order matching" in res_other.response_text
    assert res_other.source_references == []

    # Invalid authenticated user_id -> escalated
    res_unauth = await agent.execute(
        SpecializedAgentRequest(
            execution_id="e3",
            correlation_id="c3",
            conversation_id="conv-3",
            user_id="not-a-uuid",
            user_message="Check ORD-SECRET",
            intent=CustomerIntent.ORDER_STATUS_INQUIRY,
        )
    )
    assert res_unauth.status == "escalate"
    assert res_unauth.error_category == "unauthorized"


async def test_order_agent_clarification_and_service_failures() -> None:
    uid = uuid.uuid4()
    o1 = _make_order(user_id=uid, order_number="ORD-101")
    o2 = _make_order(user_id=uid, order_number="ORD-102")

    # Multiple orders without reference -> targeted clarification
    agent_multi = OrderAgent(tools=_FakeOrderTools([o1, o2]))
    res_clarify = await agent_multi.execute(
        SpecializedAgentRequest(
            execution_id="e4",
            correlation_id="c4",
            conversation_id="conv-4",
            user_id=str(uid),
            user_message="Where is my order?",
            intent=CustomerIntent.ORDER_STATUS_INQUIRY,
        )
    )
    assert "ORD-101" in res_clarify.response_text
    assert "ORD-102" in res_clarify.response_text

    # Shipment & payment service failure handled gracefully without failing order lookup
    agent_degraded = OrderAgent(
        tools=_FakeOrderTools([o1], fail_shipment=True, fail_payment=True)
    )
    res_deg = await agent_degraded.execute(
        SpecializedAgentRequest(
            execution_id="e5",
            correlation_id="c5",
            conversation_id="conv-5",
            user_id=str(uid),
            user_message="Cancel ORD-101",
            intent=CustomerIntent.ORDER_CANCELLATION,
        )
    )
    assert "ORD-101" in res_deg.response_text
    assert "could not be retrieved" in res_deg.response_text
    assert "not enabled here" in res_deg.response_text


async def test_order_agent_supervisor_integration() -> None:
    uid = uuid.uuid4()
    order = _make_order(user_id=uid, order_number="ORD-888")
    reg = AgentRegistry()
    handlers = SpecializedAgentHandlerRegistry()
    register_order_agent(
        registry=reg,
        handlers=handlers,
        tools=_FakeOrderTools([order]),
    )
    sup = SupervisorOrchestrator(registry=reg, handlers=handlers)

    resp = await sup.run(
        conversation_id="conv-sup-ord",
        user_id=str(uid),
        user_message="Track order ORD-888",
    )
    assert resp.execution_status == "completed"
    assert resp.selected_agent == "order-agent"
    assert "ORD-888" in (resp.final_response or "")
