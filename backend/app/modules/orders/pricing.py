"""Backend-authoritative Decimal pricing and totals calculation for orders."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.exceptions import BadRequestError

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
DEFAULT_SHIPPING_METHOD = "standard"
FREE_SHIPPING_THRESHOLD = Decimal("100.00")
TAX_RATE = Decimal("0.08")

SHIPPING_RATES: dict[str, Decimal] = {
    "standard": Decimal("9.99"),
    "express": Decimal("24.99"),
    "pickup": Decimal("0.00"),
}


@dataclass(frozen=True, slots=True)
class OrderTotals:
    """Immutable monetary breakdown calculated on the backend."""

    currency: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal


def quantize_money(amount: Decimal) -> Decimal:
    """Round a Decimal monetary value to 2 decimal places using half-up rounding."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_shipping_amount(
    *,
    subtotal: Decimal,
    shipping_method: str | None = None,
) -> tuple[str, Decimal]:
    """Resolve normalized shipping method and Decimal shipping cost."""
    method = (shipping_method or DEFAULT_SHIPPING_METHOD).strip().lower()
    if method not in SHIPPING_RATES:
        supported = ", ".join(sorted(SHIPPING_RATES))
        raise BadRequestError(
            f"Unsupported shipping method '{method}'. Supported methods: {supported}."
        )
    if method == "standard" and subtotal >= FREE_SHIPPING_THRESHOLD:
        return method, ZERO
    return method, quantize_money(SHIPPING_RATES[method])


def calculate_order_totals(
    *,
    subtotal: Decimal,
    currency: str,
    shipping_method: str | None = None,
    discount_amount: Decimal = ZERO,
) -> tuple[str, OrderTotals]:
    """Calculate subtotal, discount, tax, shipping, and total using Decimal math."""
    norm_subtotal = quantize_money(subtotal)
    norm_discount = quantize_money(discount_amount)

    if norm_subtotal < ZERO:
        raise BadRequestError("Order subtotal cannot be negative.")
    if norm_discount < ZERO or norm_discount > norm_subtotal:
        raise BadRequestError("Discount amount must be between 0 and subtotal.")

    taxable_amount = norm_subtotal - norm_discount
    tax_amount = quantize_money(taxable_amount * TAX_RATE)
    resolved_method, shipping_amount = calculate_shipping_amount(
        subtotal=norm_subtotal,
        shipping_method=shipping_method,
    )
    total_amount = quantize_money(taxable_amount + tax_amount + shipping_amount)

    return resolved_method, OrderTotals(
        currency=currency.strip().upper(),
        subtotal=norm_subtotal,
        discount_amount=norm_discount,
        tax_amount=tax_amount,
        shipping_amount=shipping_amount,
        total_amount=total_amount,
    )
