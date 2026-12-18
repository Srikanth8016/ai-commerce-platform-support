"""Centralized, version-controlled customer intent taxonomy and confidence policy."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class CustomerIntent(StrEnum):
    """Supported customer intent categories for routing and understanding."""

    # Shopping
    PRODUCT_SEARCH = "product_search"
    PRODUCT_RECOMMENDATION = "product_recommendation"
    PRODUCT_COMPARISON = "product_comparison"
    PRODUCT_DETAILS = "product_details"
    PRODUCT_AVAILABILITY = "product_availability"
    PRODUCT_PRICE = "product_price"

    # Orders
    ORDER_STATUS_INQUIRY = "order_status_inquiry"
    ORDER_DETAILS = "order_details"
    ORDER_CANCELLATION = "order_cancellation"
    DELIVERY_TRACKING = "delivery_tracking"
    DELAYED_DELIVERY = "delayed_delivery"

    # Returns and Refunds
    RETURN_POLICY_INQUIRY = "return_policy_inquiry"
    RETURN_REQUEST = "return_request"
    REFUND_STATUS = "refund_status"
    REFUND_INQUIRY = "refund_inquiry"

    # Customer Support
    GENERAL_QUESTION = "general_question"
    COMPLAINT = "complaint"
    DAMAGED_PRODUCT = "damaged_product"
    MISSING_ITEM = "missing_item"
    PAYMENT_ISSUE = "payment_issue"
    ACCOUNT_ISSUE = "account_issue"

    # Other
    GREETING = "greeting"
    CLARIFICATION_REQUEST = "clarification_request"
    UNKNOWN_INTENT = "unknown_intent"
    UNSUPPORTED_REQUEST = "unsupported_request"


class IntentMetadata(BaseModel):
    """Metadata and routing expectations for a taxonomy intent."""

    intent: CustomerIntent
    domain: str
    description: str
    default_agent_id: str
    required_entities: tuple[str, ...] = ()
    required_permissions: tuple[str, ...] = ()
    supports_business_operation: bool = True
    escalation_recommended: bool = False


class ConfidencePolicy(BaseModel):
    """Centralized, configurable confidence thresholds for routing decisions."""

    high_confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    clarification_threshold: float = Field(default=0.45, ge=0.0, le=1.0)


INTENT_TAXONOMY: dict[CustomerIntent, IntentMetadata] = {
    CustomerIntent.PRODUCT_SEARCH: IntentMetadata(
        intent=CustomerIntent.PRODUCT_SEARCH,
        domain="shopping",
        description="Search catalog products by keyword, category, or attributes.",
        default_agent_id="shopping-agent",
    ),
    CustomerIntent.PRODUCT_RECOMMENDATION: IntentMetadata(
        intent=CustomerIntent.PRODUCT_RECOMMENDATION,
        domain="shopping",
        description="Request personalized or use-case product recommendations.",
        default_agent_id="shopping-agent",
    ),
    CustomerIntent.PRODUCT_COMPARISON: IntentMetadata(
        intent=CustomerIntent.PRODUCT_COMPARISON,
        domain="shopping",
        description="Compare features, specs, or prices across products.",
        default_agent_id="shopping-agent",
    ),
    CustomerIntent.PRODUCT_DETAILS: IntentMetadata(
        intent=CustomerIntent.PRODUCT_DETAILS,
        domain="product",
        description="Ask about specifications or details of a specific product.",
        default_agent_id="product-agent",
    ),
    CustomerIntent.PRODUCT_AVAILABILITY: IntentMetadata(
        intent=CustomerIntent.PRODUCT_AVAILABILITY,
        domain="product",
        description="Check stock availability for a product or variant.",
        default_agent_id="product-agent",
    ),
    CustomerIntent.PRODUCT_PRICE: IntentMetadata(
        intent=CustomerIntent.PRODUCT_PRICE,
        domain="product",
        description="Inquire about pricing or discounts for a product.",
        default_agent_id="product-agent",
    ),
    CustomerIntent.ORDER_STATUS_INQUIRY: IntentMetadata(
        intent=CustomerIntent.ORDER_STATUS_INQUIRY,
        domain="orders",
        description="Check current order processing or fulfilment status.",
        default_agent_id="order-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.ORDER_DETAILS: IntentMetadata(
        intent=CustomerIntent.ORDER_DETAILS,
        domain="orders",
        description="Inspect line items or summary details of an order.",
        default_agent_id="order-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.ORDER_CANCELLATION: IntentMetadata(
        intent=CustomerIntent.ORDER_CANCELLATION,
        domain="orders",
        description="Request cancellation guidance for an existing order.",
        default_agent_id="order-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.DELIVERY_TRACKING: IntentMetadata(
        intent=CustomerIntent.DELIVERY_TRACKING,
        domain="orders",
        description="Track shipment or carrier delivery updates.",
        default_agent_id="order-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.DELAYED_DELIVERY: IntentMetadata(
        intent=CustomerIntent.DELAYED_DELIVERY,
        domain="orders",
        description="Report or inquire about a delayed shipment.",
        default_agent_id="order-agent",
        required_entities=("order_number",),
        escalation_recommended=True,
    ),
    CustomerIntent.RETURN_POLICY_INQUIRY: IntentMetadata(
        intent=CustomerIntent.RETURN_POLICY_INQUIRY,
        domain="returns",
        description="Ask about return eligibility windows and policy rules.",
        default_agent_id="return-agent",
    ),
    CustomerIntent.RETURN_REQUEST: IntentMetadata(
        intent=CustomerIntent.RETURN_REQUEST,
        domain="returns",
        description="Initiate or inquire about returning an order item.",
        default_agent_id="return-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.REFUND_STATUS: IntentMetadata(
        intent=CustomerIntent.REFUND_STATUS,
        domain="refunds",
        description="Check the settlement status of an existing refund.",
        default_agent_id="refund-agent",
        required_entities=("order_number",),
    ),
    CustomerIntent.REFUND_INQUIRY: IntentMetadata(
        intent=CustomerIntent.REFUND_INQUIRY,
        domain="refunds",
        description="Ask about refund eligibility, amounts, or timelines.",
        default_agent_id="refund-agent",
    ),
    CustomerIntent.GENERAL_QUESTION: IntentMetadata(
        intent=CustomerIntent.GENERAL_QUESTION,
        domain="support",
        description="General store policy or customer support question.",
        default_agent_id="support-agent",
    ),
    CustomerIntent.COMPLAINT: IntentMetadata(
        intent=CustomerIntent.COMPLAINT,
        domain="support",
        description="Customer complaint requiring empathetic triage or escalation.",
        default_agent_id="support-agent",
        escalation_recommended=True,
    ),
    CustomerIntent.DAMAGED_PRODUCT: IntentMetadata(
        intent=CustomerIntent.DAMAGED_PRODUCT,
        domain="support",
        description="Report an item that arrived damaged or defective.",
        default_agent_id="support-agent",
        required_entities=("order_number",),
        escalation_recommended=True,
    ),
    CustomerIntent.MISSING_ITEM: IntentMetadata(
        intent=CustomerIntent.MISSING_ITEM,
        domain="support",
        description="Report a missing item from a delivered order.",
        default_agent_id="support-agent",
        required_entities=("order_number",),
        escalation_recommended=True,
    ),
    CustomerIntent.PAYMENT_ISSUE: IntentMetadata(
        intent=CustomerIntent.PAYMENT_ISSUE,
        domain="support",
        description="Report payment failure, double charge, or billing issue.",
        default_agent_id="support-agent",
        escalation_recommended=True,
    ),
    CustomerIntent.ACCOUNT_ISSUE: IntentMetadata(
        intent=CustomerIntent.ACCOUNT_ISSUE,
        domain="support",
        description="Customer account login, profile, or verification issue.",
        default_agent_id="support-agent",
    ),
    CustomerIntent.GREETING: IntentMetadata(
        intent=CustomerIntent.GREETING,
        domain="other",
        description="Conversational greeting with no specific business action.",
        default_agent_id="support-agent",
        supports_business_operation=False,
    ),
    CustomerIntent.CLARIFICATION_REQUEST: IntentMetadata(
        intent=CustomerIntent.CLARIFICATION_REQUEST,
        domain="other",
        description="Customer message is ambiguous and requires clarification.",
        default_agent_id="supervisor-agent",
        supports_business_operation=False,
    ),
    CustomerIntent.UNKNOWN_INTENT: IntentMetadata(
        intent=CustomerIntent.UNKNOWN_INTENT,
        domain="other",
        description="Intent could not be reliably determined.",
        default_agent_id="supervisor-agent",
        supports_business_operation=False,
    ),
    CustomerIntent.UNSUPPORTED_REQUEST: IntentMetadata(
        intent=CustomerIntent.UNSUPPORTED_REQUEST,
        domain="other",
        description="Request falls outside supported e-commerce workflows.",
        default_agent_id="supervisor-agent",
        supports_business_operation=False,
    ),
}
