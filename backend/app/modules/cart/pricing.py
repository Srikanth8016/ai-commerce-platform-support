"""Backend-only Decimal pricing calculation and currency validation for carts."""

from decimal import Decimal

from app.core.exceptions import ConflictError
from app.modules.products.models import Product, ProductVariant

_MONEY_QUANT = Decimal("0.01")


def resolve_current_unit_price(
    product: Product,
    variant: ProductVariant | None,
) -> tuple[Decimal, str]:
    """Determine authoritative unit price and currency from catalog models."""
    if variant is not None and variant.price_override is not None:
        return variant.price_override.quantize(_MONEY_QUANT), product.currency

    if (
        product.sale_price is not None
        and Decimal("0.00") <= product.sale_price <= product.base_price
    ):
        return product.sale_price.quantize(_MONEY_QUANT), product.currency

    return product.base_price.quantize(_MONEY_QUANT), product.currency


def calculate_line_subtotal(unit_price: Decimal, quantity: int) -> Decimal:
    """Compute exact Decimal line subtotal."""
    return (unit_price * quantity).quantize(_MONEY_QUANT)


def calculate_cart_subtotal(line_subtotals: list[Decimal]) -> Decimal:
    """Compute exact Decimal cart subtotal from line subtotals."""
    return sum(line_subtotals, start=Decimal("0.00")).quantize(_MONEY_QUANT)


def validate_currency_consistency(*, cart_currency: str, item_currency: str) -> None:
    """Ensure all items in a cart share the same currency."""
    if cart_currency.upper() != item_currency.upper():
        raise ConflictError(
            f"Currency mismatch: cart uses '{cart_currency}', item uses '{item_currency}'."
        )
