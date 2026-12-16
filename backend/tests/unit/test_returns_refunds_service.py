"""Unit tests for return policy, state machine, Decimal refund calculator, and refund guards."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import ConflictError, ServiceUnavailableError
from app.modules.orders.models import Order, OrderItem, OrderStatus
from app.modules.payments.models import Payment, PaymentStatus
from app.modules.payments.providers.base import ProviderTimeoutError
from app.modules.refunds.calculator import calculate_return_refund
from app.modules.refunds.schemas import RefundCreateForReturnRequest
from app.modules.refunds.service import RefundService
from app.modules.returns.models import (
    ReturnItem,
    ReturnPolicy,
    ReturnReason,
    ReturnRequest,
    ReturnStatus,
)
from app.modules.returns.policy import (
    evaluate_item_return_eligibility,
    evaluate_order_return_eligibility,
)
from app.modules.returns.transitions import validate_return_transition


def _default_policy() -> ReturnPolicy:
    return ReturnPolicy(
        id=uuid.uuid4(),
        code="default",
        name="Standard 30-Day Return Policy",
        is_active=True,
        return_window_days=30,
        eligible_order_statuses=["delivered"],
        non_returnable_category_slugs=[],
        non_returnable_product_metadata_keys=["non_returnable"],
        allowed_reasons=[r.value for r in ReturnReason],
        allow_partial_returns=True,
        max_return_quantity_per_item=None,
        refund_shipping_on_defective=True,
    )


def test_return_state_machine_transitions() -> None:
    """Valid return lifecycle transitions succeed; invalid or terminal ones raise 409."""
    assert validate_return_transition(ReturnStatus.REQUESTED, ReturnStatus.APPROVED) == (
        ReturnStatus.APPROVED
    )
    assert validate_return_transition(ReturnStatus.APPROVED, ReturnStatus.RECEIVED) == (
        ReturnStatus.RECEIVED
    )
    assert validate_return_transition(ReturnStatus.RECEIVED, ReturnStatus.INSPECTING) == (
        ReturnStatus.INSPECTING
    )
    assert validate_return_transition(
        ReturnStatus.INSPECTING, ReturnStatus.APPROVED_FOR_REFUND
    ) == ReturnStatus.APPROVED_FOR_REFUND

    with pytest.raises(ConflictError):
        validate_return_transition(ReturnStatus.REQUESTED, ReturnStatus.COMPLETED)
    with pytest.raises(ConflictError):
        validate_return_transition(ReturnStatus.REJECTED, ReturnStatus.APPROVED)
    with pytest.raises(ConflictError):
        validate_return_transition(ReturnStatus.COMPLETED, ReturnStatus.CANCELLED)


def test_return_policy_eligibility_checks() -> None:
    """Policy rejects undelivered orders, expired windows, and non-returnable items."""
    policy = _default_policy()
    now = datetime.now(UTC)

    pending_order = Order(
        id=uuid.uuid4(),
        order_number="ORD-1",
        user_id=uuid.uuid4(),
        status=OrderStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    with pytest.raises(ConflictError, match="not eligible for return"):
        evaluate_order_return_eligibility(
            policy=policy,
            order=pending_order,
            reason=ReturnReason.DAMAGED,
            delivered_at=None,
            is_partial_return=False,
            now=now,
        )

    old_order = Order(
        id=uuid.uuid4(),
        order_number="ORD-2",
        user_id=uuid.uuid4(),
        status=OrderStatus.DELIVERED,
        created_at=now - timedelta(days=45),
        updated_at=now - timedelta(days=45),
    )
    with pytest.raises(ConflictError, match="outside the 30-day return window"):
        evaluate_order_return_eligibility(
            policy=policy,
            order=old_order,
            reason=ReturnReason.CHANGED_MIND,
            delivered_at=now - timedelta(days=40),
            is_partial_return=False,
            now=now,
        )

    non_ret_item = OrderItem(
        id=uuid.uuid4(),
        order_id=old_order.id,
        product_name_snapshot="Final Sale Item",
        sku_snapshot="SKU-FS",
        unit_price=Decimal("20.00"),
        quantity=1,
        line_subtotal=Decimal("20.00"),
        currency="USD",
        product_metadata_snapshot={"non_returnable": True},
    )
    with pytest.raises(ConflictError, match="non-returnable"):
        evaluate_item_return_eligibility(
            policy=policy,
            order_item=non_ret_item,
            product=None,
            requested_quantity=1,
        )


def test_refund_calculator_tax_discount_and_cap() -> None:
    """Calculator allocates tax/discount proportionally and caps at remaining balance."""
    policy = _default_policy()
    order_id = uuid.uuid4()
    oi_id = uuid.uuid4()

    order = Order(
        id=order_id,
        order_number="ORD-CALC",
        user_id=uuid.uuid4(),
        status=OrderStatus.DELIVERED,
        currency="USD",
        subtotal=Decimal("100.00"),
        discount_amount=Decimal("10.00"),
        tax_amount=Decimal("7.20"),
        shipping_amount=Decimal("9.99"),
        total_amount=Decimal("107.19"),
        items=[
            OrderItem(
                id=oi_id,
                order_id=order_id,
                product_name_snapshot="Item A",
                sku_snapshot="SKU-A",
                unit_price=Decimal("50.00"),
                quantity=2,
                line_subtotal=Decimal("100.00"),
                currency="USD",
            )
        ],
    )
    payment = Payment(
        id=uuid.uuid4(),
        order_id=order_id,
        user_id=order.user_id,
        provider="sandbox",
        provider_payment_id="sbx_pay_calc",
        idempotency_key="idem",
        request_fingerprint="fp",
        amount=Decimal("107.19"),
        currency="USD",
        status=PaymentStatus.CAPTURED,
    )
    ret = ReturnRequest(
        id=uuid.uuid4(),
        return_number="RET-CALC",
        order_id=order_id,
        user_id=order.user_id,
        status=ReturnStatus.APPROVED_FOR_REFUND,
        return_reason=ReturnReason.CHANGED_MIND,
        items=[
            ReturnItem(
                id=uuid.uuid4(),
                order_item_id=oi_id,
                quantity_requested=1,
                quantity_approved=1,
                quantity_received=1,
                quantity_accepted=1,
                quantity_rejected=0,
            )
        ],
    )

    calc = calculate_return_refund(
        order=order,
        payment=payment,
        return_request=ret,
        prior_refunded_amount=Decimal("0.00"),
        policy=policy,
    )
    assert calc.items_subtotal == Decimal("50.00")
    assert calc.discount_share == Decimal("5.00")
    assert calc.tax_share == Decimal("3.60")
    assert calc.shipping_share == Decimal("0.00")
    assert calc.refundable_amount == Decimal("48.60")

    with pytest.raises(ConflictError, match="No refundable balance"):
        calculate_return_refund(
            order=order,
            payment=payment,
            return_request=ret,
            prior_refunded_amount=Decimal("107.19"),
            policy=policy,
        )


@pytest.mark.asyncio
async def test_refund_service_handles_provider_timeout_safely() -> None:
    """Provider timeout marks refund processing and raises 503 without losing record."""
    order_id = uuid.uuid4()
    oi_id = uuid.uuid4()
    ret_id = uuid.uuid4()
    user_id = uuid.uuid4()

    order = Order(
        id=order_id,
        order_number="ORD-TO",
        user_id=user_id,
        status=OrderStatus.DELIVERED,
        currency="USD",
        subtotal=Decimal("50.00"),
        discount_amount=Decimal("0.00"),
        tax_amount=Decimal("4.00"),
        shipping_amount=Decimal("0.00"),
        total_amount=Decimal("54.00"),
        items=[
            OrderItem(
                id=oi_id,
                order_id=order_id,
                product_name_snapshot="Item",
                sku_snapshot="SKU-1",
                unit_price=Decimal("50.00"),
                quantity=1,
                line_subtotal=Decimal("50.00"),
                currency="USD",
            )
        ],
    )
    payment = Payment(
        id=uuid.uuid4(),
        order_id=order_id,
        user_id=user_id,
        provider="sandbox",
        provider_payment_id="sbx_pay_to",
        idempotency_key="idem",
        request_fingerprint="fp",
        amount=Decimal("54.00"),
        currency="USD",
        status=PaymentStatus.CAPTURED,
    )
    ret = ReturnRequest(
        id=ret_id,
        return_number="RET-TO",
        order_id=order_id,
        user_id=user_id,
        status=ReturnStatus.APPROVED_FOR_REFUND,
        return_reason=ReturnReason.DAMAGED,
        items=[
            ReturnItem(
                id=uuid.uuid4(),
                order_item_id=oi_id,
                quantity_requested=1,
                quantity_approved=1,
                quantity_received=1,
                quantity_accepted=1,
                quantity_rejected=0,
            )
        ],
    )

    session = AsyncMock()
    session.begin_nested = MagicMock(
        return_value=AsyncMock(__aenter__=AsyncMock(), __aexit__=AsyncMock(return_value=False))
    )
    provider = MagicMock()
    provider.provider_name = "sandbox"
    provider.create_refund = AsyncMock(side_effect=ProviderTimeoutError("timeout"))

    service = RefundService(session=session, provider=provider)
    service._returns.get_by_id = AsyncMock(return_value=ret)  # type: ignore[method-assign]
    service._returns.get_active_policy = AsyncMock(return_value=_default_policy())  # type: ignore[method-assign]
    service._refunds.get_by_idempotency_key = AsyncMock(return_value=None)  # type: ignore[method-assign]
    service._refunds.has_committed_refund_for_return = AsyncMock(return_value=False)  # type: ignore[method-assign]
    service._refunds.sum_committed_refunds_for_payment = AsyncMock(return_value=Decimal("0.00"))  # type: ignore[method-assign]
    service._refunds.add_refund = AsyncMock()  # type: ignore[method-assign]
    service._refunds.save = AsyncMock()  # type: ignore[method-assign]
    service._orders.get_by_id = AsyncMock(return_value=order)  # type: ignore[method-assign]
    service._payments.list_for_order = AsyncMock(return_value=[payment])  # type: ignore[method-assign]
    service._payments.get_by_id = AsyncMock(return_value=payment)  # type: ignore[method-assign]

    with pytest.raises(ServiceUnavailableError, match="marked processing"):
        await service.issue_refund_for_return(
            return_id=ret_id,
            actor_id=uuid.uuid4(),
            payload=RefundCreateForReturnRequest(idempotency_key="rfd-timeout-001"),
        )
