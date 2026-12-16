"""Explicit order status transition matrix and validation helpers."""

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.orders.models import OrderStatus

ALLOWED_ORDER_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.PENDING: frozenset({OrderStatus.CONFIRMED, OrderStatus.CANCELLED}),
    OrderStatus.CONFIRMED: frozenset({OrderStatus.PROCESSING, OrderStatus.CANCELLED}),
    OrderStatus.PROCESSING: frozenset({OrderStatus.SHIPPED, OrderStatus.CANCELLED}),
    OrderStatus.SHIPPED: frozenset({OrderStatus.DELIVERED}),
    OrderStatus.DELIVERED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
}

CUSTOMER_CANCELLABLE_STATUSES: frozenset[OrderStatus] = frozenset(
    {OrderStatus.PENDING, OrderStatus.CONFIRMED}
)


def parse_order_status(value: str | OrderStatus) -> OrderStatus:
    """Parse a raw status string into OrderStatus or raise BadRequestError."""
    if isinstance(value, OrderStatus):
        return value
    try:
        return OrderStatus(value)
    except ValueError as exc:
        raise BadRequestError(f"Unsupported order status: '{value}'.") from exc


def validate_order_transition(
    current_status: str | OrderStatus,
    target_status: str | OrderStatus,
) -> OrderStatus:
    """Validate an order status transition against the state machine matrix."""
    current = parse_order_status(current_status)
    target = parse_order_status(target_status)

    if current == target:
        raise ConflictError(f"Order is already in '{target.value}' status.")

    allowed = ALLOWED_ORDER_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid order status transition from '{current.value}' to '{target.value}'."
        )
    return target


def is_customer_cancellable(current_status: str | OrderStatus) -> bool:
    """Return True when a customer is permitted to cancel an order in this status."""
    return parse_order_status(current_status) in CUSTOMER_CANCELLABLE_STATUSES
