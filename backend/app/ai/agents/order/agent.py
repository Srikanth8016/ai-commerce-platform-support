"""Order Agent implementing verified order, shipment, and payment inquiries."""

from __future__ import annotations

import importlib.util
import time
import uuid
from typing import Any

from app.ai.agents.base import (
    SpecializedAgentRequest,
    SpecializedAgentResult,
)
from app.ai.agents.order.state import OrderAgentState
from app.ai.agents.order.tools import OrderToolsPort
from app.ai.routing.entities import EntityExtractorService
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.modules.orders.schemas import OrderResponse

logger = get_logger("app.ai.order")


class OrderAgent:
    """Specialized agent for authenticated customer order & delivery inquiries."""

    agent_id: str = "order-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: OrderToolsPort,
        entity_extractor: EntityExtractorService | None = None,
    ) -> None:
        self._tools = tools
        self._entities = entity_extractor or EntityExtractorService()

    async def node_validate_and_clarify(
        self, state: OrderAgentState
    ) -> OrderAgentState:
        """Verify authenticated customer UUID and resolve or request order reference."""
        try:
            customer_uuid = uuid.UUID(str(state.get("user_id", "")))
        except ValueError:
            return {
                **state,
                "execution_status": "escalated",
                "error_category": "unauthorized",
                "error_message": "Valid authenticated customer identity is required.",
                "final_response": (
                    "Authentication is required to access your order details."
                ),
            }

        entities = self._entities.extract(state["customer_message"])
        order_ref = entities.order_number or state.get("order_reference")

        if not order_ref:
            recent = await self._tools.get_customer_orders(
                user_id=customer_uuid,
                limit=5,
            )
            if not recent.items:
                return {
                    **state,
                    "verified_customer_id": str(customer_uuid),
                    "clarification_required": True,
                    "missing_information": ["order_number"],
                    "clarification_prompt": (
                        "I could not find any orders on your account. "
                        "Could you share your order number if you placed one recently?"
                    ),
                    "execution_status": "completed",
                }
            order_nums = ", ".join(item.order_number for item in recent.items[:3])
            prompt = (
                "Could you share your order number so I can check its status?"
                if len(recent.items) == 1
                else f"You have multiple recent orders ({order_nums}). "
                "Which order number would you like me to check?"
            )
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "clarification_required": True,
                "missing_information": ["order_number"],
                "clarification_prompt": prompt,
                "execution_status": "completed",
            }

        return {
            **state,
            "verified_customer_id": str(customer_uuid),
            "order_reference": order_ref,
            "clarification_required": False,
            "execution_status": "running",
        }

    @staticmethod
    def route_after_validate(state: OrderAgentState) -> str:
        if state.get("execution_status") == "escalated":
            return "escalate"
        if state.get("clarification_required"):
            return "clarify"
        return "retrieve"

    async def node_retrieve_and_respond(
        self, state: OrderAgentState
    ) -> OrderAgentState:
        """Retrieve verified order, shipment, tracking, and payment facts."""
        started = time.perf_counter()
        customer_uuid = uuid.UUID(str(state["verified_customer_id"]))
        order_ref = str(state["order_reference"])

        try:
            order: OrderResponse = await self._tools.get_order_by_reference(
                order_reference=order_ref,
                user_id=customer_uuid,
            )
        except NotFoundError:
            logger.info(
                "order_agent_lookup_not_found",
                execution_id=state["execution_id"],
                conversation_id=state["conversation_id"],
            )
            return {
                **state,
                "execution_status": "completed",
                "final_response": (
                    f"No order matching '{order_ref}' was found on your account."
                ),
            }

        # Strict ownership guard
        if order.user_id != customer_uuid:
            return {
                **state,
                "execution_status": "escalated",
                "error_category": "ownership_mismatch",
                "error_message": "Order ownership verification failed.",
                "final_response": (
                    f"No order matching '{order_ref}' was found on your account."
                ),
            }

        # Retrieve shipments & tracking safely
        shipments = []
        tracking_events = []
        shipment_unavailable = False
        try:
            shipments = await self._tools.get_shipment_details(
                order_id=order.id,
                user_id=customer_uuid,
            )
            if shipments:
                tracking_events = await self._tools.get_tracking_information(
                    shipment_id=shipments[0].id,
                    user_id=customer_uuid,
                )
        except Exception:
            shipment_unavailable = True

        # Retrieve payments safely
        payments = []
        payment_unavailable = False
        try:
            payments = await self._tools.get_payment_status(
                order_id=order.id,
                user_id=customer_uuid,
            )
        except Exception:
            payment_unavailable = True

        intent = state.get("detected_intent", CustomerIntent.ORDER_STATUS_INQUIRY.value)
        response_text = self._format_order_response(
            order=order,
            shipments=shipments,
            tracking_events=tracking_events,
            payments=payments,
            shipment_unavailable=shipment_unavailable,
            payment_unavailable=payment_unavailable,
            intent=intent,
        )

        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "order_agent_lookup_completed",
            execution_id=state["execution_id"],
            conversation_id=state["conversation_id"],
            order_lookup="found",
            shipment_lookup="unavailable" if shipment_unavailable else f"{len(shipments)}",
            payment_lookup="unavailable" if payment_unavailable else f"{len(payments)}",
            duration_ms=round(duration_ms, 2),
        )

        return {
            **state,
            "order_details": order.model_dump(mode="json"),
            "shipment_details": [s.model_dump(mode="json") for s in shipments],
            "tracking_information": [t.model_dump(mode="json") for t in tracking_events],
            "payment_details": [p.model_dump(mode="json") for p in payments],
            "shipment_unavailable": shipment_unavailable,
            "payment_unavailable": payment_unavailable,
            "execution_status": "completed",
            "final_response": response_text,
        }

    @staticmethod
    def _format_order_response(
        *,
        order: OrderResponse,
        shipments: list[Any],
        tracking_events: list[Any],
        payments: list[Any],
        shipment_unavailable: bool,
        payment_unavailable: bool,
        intent: str,
    ) -> str:
        lines = [
            f"Order {order.order_number}: status is '{order.status.value}', "
            f"payment status is '{order.payment_status.value}', "
            f"fulfillment is '{order.fulfillment_status.value}'. "
            f"Total: {order.currency} {order.total_amount}."
        ]

        if shipments:
            shp = shipments[0]
            trk = f" (Tracking: {shp.tracking_number})" if shp.tracking_number else ""
            lines.append(
                f"Shipment {shp.shipment_number} via {shp.carrier_code}: "
                f"status '{shp.status}'{trk}."
            )
            if tracking_events:
                latest = tracking_events[-1]
                lines.append(f"Latest tracking update: {latest.description}.")
        elif shipment_unavailable:
            lines.append("Live shipment tracking information could not be retrieved right now.")
        else:
            lines.append("No shipment has been dispatched yet for this order.")

        if payments:
            pay = payments[0]
            lines.append(
                f"Payment record: status '{pay.status}', "
                f"method '{pay.payment_method_type}', amount {pay.currency} {pay.amount}."
            )
        elif payment_unavailable:
            lines.append("Payment details could not be retrieved right now.")

        if intent == CustomerIntent.ORDER_CANCELLATION.value:
            lines.append(
                "Note: Automated cancellation is not enabled here; please use "
                "your Order Details page or contact support to request cancellation."
            )

        return "\n".join(lines)

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(OrderAgentState)
        graph.add_node("validate", self.node_validate_and_clarify)
        graph.add_node("retrieve", self.node_retrieve_and_respond)
        graph.set_entry_point("validate")
        graph.add_conditional_edges(
            "validate",
            self.route_after_validate,
            {
                "clarify": END,
                "escalate": END,
                "retrieve": "retrieve",
            },
        )
        graph.add_edge("retrieve", END)
        return graph.compile()

    async def execute(
        self, request: SpecializedAgentRequest
    ) -> SpecializedAgentResult:
        initial: OrderAgentState = {
            "execution_id": request.execution_id,
            "correlation_id": request.correlation_id,
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "customer_message": request.user_message,
            "detected_intent": request.intent.value,
            "order_reference": request.entities.order_number,
            "extracted_entities": request.entities.model_dump(mode="json"),
            "execution_status": "pending",
        }

        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: OrderAgentState = await compiled.ainvoke(initial)
        else:
            state = await self.node_validate_and_clarify(initial)
            if self.route_after_validate(state) == "retrieve":
                final_state = await self.node_retrieve_and_respond(state)
            else:
                final_state = state

        if final_state.get("execution_status") == "escalated":
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="escalate",
                response_text=final_state.get("final_response") or "",
                escalation_reason=final_state.get("error_message"),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )

        order_dict = final_state.get("order_details")
        refs = (
            [str(order_dict["id"])]
            if isinstance(order_dict, dict) and "id" in order_dict
            else []
        )
        response_text = (
            final_state.get("clarification_prompt")
            or final_state.get("final_response")
            or "Please share your order number."
        )
        return SpecializedAgentResult(
            agent_id=self.agent_id,
            status="completed",
            response_text=response_text,
            source_references=refs,
            metadata={
                "missing_information": final_state.get("missing_information", []),
                "shipment_unavailable": final_state.get("shipment_unavailable", False),
                "payment_unavailable": final_state.get("payment_unavailable", False),
            },
        )
