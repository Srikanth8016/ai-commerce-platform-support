"""Backend-authoritative Decimal refund calculation with tax and discount allocation."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.exceptions import ConflictError
from app.modules.orders.models import Order
from app.modules.payments.models import Payment
from app.modules.returns.models import ReturnPolicy, ReturnReason, ReturnRequest

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
_SHIPPING_REFUND_REASONS = frozenset(
    {
        ReturnReason.DEFECTIVE.value,
        ReturnReason.DAMAGED.value,
        ReturnReason.WRONG_ITEM.value,
        ReturnReason.MISSING_ITEM.value,
    }
)


def quantize_money(amount: Decimal) -> Decimal:
    """Round Decimal monetary values to 2 decimal places using half-up rounding."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class RefundCalculation:
    """Breakdown of eligible refundable amount calculated on the backend."""

    items_subtotal: Decimal
    discount_share: Decimal
    tax_share: Decimal
    shipping_share: Decimal
    refundable_amount: Decimal
    remaining_payment_balance: Decimal
    currency: str


def calculate_return_refund(
    *,
    order: Order,
    payment: Payment,
    return_request: ReturnRequest,
    prior_refunded_amount: Decimal,
    policy: ReturnPolicy | None = None,
) -> RefundCalculation:
    """Calculate eligible refund amount for accepted return items using Decimal math."""
    remaining_balance = quantize_money(payment.amount - prior_refunded_amount)
    if remaining_balance <= ZERO:
        raise ConflictError("No refundable balance remains on this payment.")

    order_items_by_id = {item.id: item for item in order.items}
    items_subtotal = ZERO
    accepted_units = 0
    for ret_item in return_request.items:
        if ret_item.quantity_accepted <= 0:
            continue
        order_item = order_items_by_id.get(ret_item.order_item_id)
        if order_item is None:
            continue
        accepted_units += ret_item.quantity_accepted
        items_subtotal += quantize_money(order_item.unit_price * ret_item.quantity_accepted)

    if items_subtotal <= ZERO:
        raise ConflictError("Return request has no accepted items eligible for refund.")

    if order.subtotal > ZERO:
        ratio = items_subtotal / order.subtotal
        discount_share = quantize_money(order.discount_amount * ratio)
        tax_share = quantize_money(order.tax_amount * ratio)
    else:
        discount_share = ZERO
        tax_share = ZERO

    include_shipping = (
        policy is not None
        and policy.refund_shipping_on_defective
        and return_request.return_reason in _SHIPPING_REFUND_REASONS
        and prior_refunded_amount == ZERO
        and accepted_units == sum(i.quantity for i in order.items)
    )
    shipping_share = quantize_money(order.shipping_amount) if include_shipping else ZERO

    raw_total = quantize_money(items_subtotal - discount_share + tax_share + shipping_share)
    if raw_total <= ZERO:
        raise ConflictError("Calculated refund amount must be greater than zero.")

    refundable_amount = min(raw_total, remaining_balance)
    return RefundCalculation(
        items_subtotal=items_subtotal,
        discount_share=discount_share,
        tax_share=tax_share,
        shipping_share=shipping_share,
        refundable_amount=refundable_amount,
        remaining_payment_balance=remaining_balance,
        currency=payment.currency.upper(),
    )
