"""Configurable return policy evaluation with explainable eligibility decisions."""

from datetime import UTC, datetime, timedelta

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.orders.models import Order, OrderItem
from app.modules.products.models import Product
from app.modules.returns.models import ReturnPolicy, ReturnReason


def evaluate_order_return_eligibility(
    *,
    policy: ReturnPolicy,
    order: Order,
    reason: ReturnReason,
    delivered_at: datetime | None,
    is_partial_return: bool,
    now: datetime | None = None,
) -> None:
    """Validate order-level return eligibility against the configured ReturnPolicy."""
    if not policy.is_active:
        raise ConflictError("Return policy is currently inactive.")

    if order.status not in set(policy.eligible_order_statuses):
        allowed = ", ".join(policy.eligible_order_statuses)
        raise ConflictError(
            f"Order in '{order.status}' status is not eligible for return "
            f"(eligible statuses: {allowed})."
        )

    if reason.value not in set(policy.allowed_reasons):
        raise BadRequestError(
            f"Return reason '{reason.value}' is not permitted by policy '{policy.code}'."
        )

    if is_partial_return and not policy.allow_partial_returns:
        raise BadRequestError(
            f"Partial returns are not permitted under policy '{policy.code}'."
        )

    reference_dt = delivered_at or order.updated_at or order.created_at
    if reference_dt.tzinfo is None:
        reference_dt = reference_dt.replace(tzinfo=UTC)
    current_dt = now or datetime.now(UTC)
    deadline = reference_dt + timedelta(days=policy.return_window_days)
    if current_dt > deadline:
        raise ConflictError(
            f"Order is outside the {policy.return_window_days}-day return window "
            f"(deadline was {deadline.date().isoformat()})."
        )


def evaluate_item_return_eligibility(
    *,
    policy: ReturnPolicy,
    order_item: OrderItem,
    product: Product | None,
    requested_quantity: int,
    category_slugs: set[str] | None = None,
) -> None:
    """Validate product-level non-returnable rules and per-item quantity limits."""
    if (
        policy.max_return_quantity_per_item is not None
        and requested_quantity > policy.max_return_quantity_per_item
    ):
        raise BadRequestError(
            f"Requested quantity ({requested_quantity}) exceeds policy limit of "
            f"{policy.max_return_quantity_per_item} per item."
        )

    metadata = (
        dict(product.metadata_json or {})
        if product is not None
        else dict(order_item.product_metadata_snapshot or {})
    )
    for key in policy.non_returnable_product_metadata_keys:
        if bool(metadata.get(key)):
            raise ConflictError(
                f"Item '{order_item.product_name_snapshot}' is marked non-returnable."
            )

    if category_slugs and policy.non_returnable_category_slugs:
        blocked = set(policy.non_returnable_category_slugs)
        overlap = blocked & category_slugs
        if overlap:
            raise ConflictError(
                f"Item '{order_item.product_name_snapshot}' belongs to a non-returnable category."
            )
