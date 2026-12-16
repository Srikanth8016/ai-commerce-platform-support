"""Unit tests for order pricing, state transitions, fingerprinting, and service guards."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.orders.models import (
    FulfillmentStatus,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    PaymentStatus,
)
from app.modules.orders.pricing import calculate_order_totals
from app.modules.orders.schemas import AddressSnapshot, CheckoutRequest
from app.modules.orders.service import OrderService, compute_checkout_fingerprint
from app.modules.orders.transitions import is_customer_cancellable, validate_order_transition


def _sample_address(line1: str = "123 Market St") -> AddressSnapshot:
    return AddressSnapshot(
        full_name="Asha Rao",
        phone_number="+14155550199",
        line1=line1,
        line2="Suite 400",
        city="San Francisco",
        state="CA",
        postal_code="94105",
        country="us",
    )


def _sample_checkout_request(
    *,
    idempotency_key: str = "checkout-key-0001",
    shipping_method: str = "standard",
    billing_address: AddressSnapshot | None = None,
) -> CheckoutRequest:
    return CheckoutRequest(
        shipping_address=_sample_address(),
        billing_address=billing_address,
        shipping_method=shipping_method,
        customer_notes="Leave at front desk",
        idempotency_key=idempotency_key,
    )


def test_order_pricing_decimal_precision_and_shipping_threshold() -> None:
    """Order totals use exact Decimal rounding and free standard shipping >= $100."""
    method_low, totals_low = calculate_order_totals(
        subtotal=Decimal("50.00"),
        currency="usd",
        shipping_method="standard",
    )
    assert method_low == "standard"
    assert totals_low.currency == "USD"
    assert totals_low.tax_amount == Decimal("4.00")
    assert totals_low.shipping_amount == Decimal("9.99")
    assert totals_low.total_amount == Decimal("63.99")

    method_free, totals_free = calculate_order_totals(
        subtotal=Decimal("100.00"),
        currency="USD",
        shipping_method="standard",
    )
    assert method_free == "standard"
    assert totals_free.shipping_amount == Decimal("0.00")
    assert totals_free.tax_amount == Decimal("8.00")
    assert totals_free.total_amount == Decimal("108.00")

    method_exp, totals_exp = calculate_order_totals(
        subtotal=Decimal("12.34"),
        currency="USD",
        shipping_method="express",
    )
    assert method_exp == "express"
    assert totals_exp.tax_amount == Decimal("0.99")
    assert totals_exp.shipping_amount == Decimal("24.99")
    assert totals_exp.total_amount == Decimal("38.32")

    with pytest.raises(BadRequestError):
        calculate_order_totals(
            subtotal=Decimal("20.00"),
            currency="USD",
            shipping_method="drone",
        )


def test_order_transition_matrix_allows_valid_and_rejects_invalid() -> None:
    """State machine allows valid lifecycle edges and blocks invalid or terminal jumps."""
    assert validate_order_transition(OrderStatus.PENDING, OrderStatus.CONFIRMED) == (
        OrderStatus.CONFIRMED
    )
    assert validate_order_transition(OrderStatus.PENDING, OrderStatus.CANCELLED) == (
        OrderStatus.CANCELLED
    )
    assert validate_order_transition(OrderStatus.CONFIRMED, OrderStatus.PROCESSING) == (
        OrderStatus.PROCESSING
    )
    assert validate_order_transition(OrderStatus.PROCESSING, OrderStatus.SHIPPED) == (
        OrderStatus.SHIPPED
    )
    assert validate_order_transition(OrderStatus.SHIPPED, OrderStatus.DELIVERED) == (
        OrderStatus.DELIVERED
    )

    with pytest.raises(ConflictError):
        validate_order_transition(OrderStatus.PENDING, OrderStatus.SHIPPED)

    with pytest.raises(ConflictError):
        validate_order_transition(OrderStatus.DELIVERED, OrderStatus.CANCELLED)

    with pytest.raises(ConflictError):
        validate_order_transition(OrderStatus.CANCELLED, OrderStatus.CONFIRMED)

    with pytest.raises(ConflictError):
        validate_order_transition(OrderStatus.PENDING, OrderStatus.PENDING)


def test_customer_cancellable_statuses() -> None:
    """Customers may only cancel orders in pending or confirmed status."""
    assert is_customer_cancellable(OrderStatus.PENDING) is True
    assert is_customer_cancellable(OrderStatus.CONFIRMED) is True
    assert is_customer_cancellable(OrderStatus.PROCESSING) is False
    assert is_customer_cancellable(OrderStatus.SHIPPED) is False
    assert is_customer_cancellable(OrderStatus.DELIVERED) is False
    assert is_customer_cancellable(OrderStatus.CANCELLED) is False


def test_checkout_fingerprint_is_deterministic_and_normalizes_billing() -> None:
    """Defaulting billing_address to shipping_address produces the same fingerprint."""
    req_default = _sample_checkout_request(billing_address=None)
    req_explicit = _sample_checkout_request(billing_address=_sample_address())
    req_other = _sample_checkout_request(shipping_method="express")

    assert compute_checkout_fingerprint(req_default) == compute_checkout_fingerprint(req_explicit)
    assert compute_checkout_fingerprint(req_default) != compute_checkout_fingerprint(req_other)


@pytest.mark.asyncio
async def test_order_service_checkout_rejects_empty_cart() -> None:
    """Checkout fails with BadRequestError when the customer has no active cart."""
    session = AsyncMock()
    service = OrderService(session)
    service._orders.get_by_idempotency_key = AsyncMock(return_value=None)  # type: ignore[method-assign]
    service._carts.get_active_by_user = AsyncMock(return_value=None)  # type: ignore[method-assign]

    with pytest.raises(BadRequestError, match="Active cart is empty"):
        await service.checkout(
            user_id=uuid.uuid4(),
            payload=_sample_checkout_request(),
        )


@pytest.mark.asyncio
async def test_order_service_checkout_idempotency_replay_and_mismatch() -> None:
    """Matching idempotency key replays existing order; mismatched payload raises ConflictError."""
    user_id = uuid.uuid4()
    req = _sample_checkout_request(idempotency_key="idem-replay-1234")
    fingerprint = compute_checkout_fingerprint(req)
    now = datetime.now(UTC)

    existing_order = Order(
        id=uuid.uuid4(),
        order_number="ORD-20261216-ABCD1234",
        user_id=user_id,
        status=OrderStatus.PENDING,
        payment_status=PaymentStatus.PENDING,
        fulfillment_status=FulfillmentStatus.UNFULFILLED,
        currency="USD",
        subtotal=Decimal("50.00"),
        discount_amount=Decimal("0.00"),
        tax_amount=Decimal("4.00"),
        shipping_amount=Decimal("9.99"),
        total_amount=Decimal("63.99"),
        shipping_address_snapshot=req.shipping_address.model_dump(mode="json"),
        billing_address_snapshot=req.shipping_address.model_dump(mode="json"),
        shipping_method="standard",
        customer_notes=req.customer_notes,
        idempotency_key=req.idempotency_key,
        request_fingerprint=fingerprint,
        refund_required=False,
        created_at=now,
        updated_at=now,
        items=[
            OrderItem(
                id=uuid.uuid4(),
                order_id=uuid.uuid4(),
                product_id=uuid.uuid4(),
                variant_id=None,
                product_name_snapshot="Test Item",
                sku_snapshot="SKU-1",
                variant_name_snapshot=None,
                unit_price=Decimal("50.00"),
                quantity=1,
                line_subtotal=Decimal("50.00"),
                currency="USD",
                product_metadata_snapshot={},
                created_at=now,
            )
        ],
        status_history=[
            OrderStatusHistory(
                id=uuid.uuid4(),
                order_id=uuid.uuid4(),
                previous_status=None,
                new_status=OrderStatus.PENDING,
                reason="Order created via checkout",
                notes=None,
                changed_by=user_id,
                created_at=now,
            )
        ],
    )

    session = AsyncMock()
    service = OrderService(session)
    service._orders.get_by_idempotency_key = AsyncMock(return_value=existing_order)  # type: ignore[method-assign]

    replayed, created = await service.checkout(user_id=user_id, payload=req)
    assert created is False
    assert replayed.id == existing_order.id
    assert replayed.order_number == existing_order.order_number

    mismatched_req = _sample_checkout_request(
        idempotency_key="idem-replay-1234",
        shipping_method="express",
    )
    with pytest.raises(ConflictError, match="different checkout payload"):
        await service.checkout(user_id=user_id, payload=mismatched_req)
