"""Centralized shipment lifecycle state machine and transition validation."""

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.shipping.models import ShipmentStatus

ALLOWED_SHIPMENT_TRANSITIONS: dict[ShipmentStatus, frozenset[ShipmentStatus]] = {
    ShipmentStatus.PENDING: frozenset(
        {
            ShipmentStatus.READY_TO_SHIP,
            ShipmentStatus.PACKED,
            ShipmentStatus.CANCELLED,
        }
    ),
    ShipmentStatus.READY_TO_SHIP: frozenset(
        {
            ShipmentStatus.PACKED,
            ShipmentStatus.CANCELLED,
        }
    ),
    ShipmentStatus.PACKED: frozenset(
        {
            ShipmentStatus.DISPATCHED,
            ShipmentStatus.CANCELLED,
        }
    ),
    ShipmentStatus.DISPATCHED: frozenset(
        {
            ShipmentStatus.IN_TRANSIT,
            ShipmentStatus.OUT_FOR_DELIVERY,
            ShipmentStatus.DELIVERED,
            ShipmentStatus.DELIVERY_FAILED,
            ShipmentStatus.RETURNED_TO_SENDER,
        }
    ),
    ShipmentStatus.IN_TRANSIT: frozenset(
        {
            ShipmentStatus.OUT_FOR_DELIVERY,
            ShipmentStatus.DELIVERED,
            ShipmentStatus.DELIVERY_FAILED,
            ShipmentStatus.RETURNED_TO_SENDER,
        }
    ),
    ShipmentStatus.OUT_FOR_DELIVERY: frozenset(
        {
            ShipmentStatus.DELIVERED,
            ShipmentStatus.DELIVERY_FAILED,
            ShipmentStatus.RETURNED_TO_SENDER,
        }
    ),
    ShipmentStatus.DELIVERY_FAILED: frozenset(
        {
            ShipmentStatus.IN_TRANSIT,
            ShipmentStatus.OUT_FOR_DELIVERY,
            ShipmentStatus.DELIVERED,
            ShipmentStatus.RETURNED_TO_SENDER,
        }
    ),
    ShipmentStatus.DELIVERED: frozenset(),
    ShipmentStatus.RETURNED_TO_SENDER: frozenset(),
    ShipmentStatus.CANCELLED: frozenset(),
}

CANCELLABLE_SHIPMENT_STATUSES: frozenset[ShipmentStatus] = frozenset(
    {
        ShipmentStatus.PENDING,
        ShipmentStatus.READY_TO_SHIP,
        ShipmentStatus.PACKED,
    }
)

ACTIVE_FULFILLMENT_STATUSES: frozenset[ShipmentStatus] = frozenset(
    {
        ShipmentStatus.DISPATCHED,
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.OUT_FOR_DELIVERY,
        ShipmentStatus.DELIVERED,
        ShipmentStatus.DELIVERY_FAILED,
    }
)


def parse_shipment_status(value: str | ShipmentStatus) -> ShipmentStatus:
    """Parse a raw status string into ShipmentStatus or raise BadRequestError."""
    if isinstance(value, ShipmentStatus):
        return value
    try:
        return ShipmentStatus(value)
    except ValueError as exc:
        raise BadRequestError(f"Unsupported shipment status: '{value}'.") from exc


def validate_shipment_transition(
    current_status: str | ShipmentStatus,
    target_status: str | ShipmentStatus,
) -> ShipmentStatus:
    """Validate a shipment transition against ALLOWED_SHIPMENT_TRANSITIONS."""
    current = parse_shipment_status(current_status)
    target = parse_shipment_status(target_status)

    if current == target:
        raise ConflictError(f"Shipment is already in '{target.value}' status.")

    allowed = ALLOWED_SHIPMENT_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid shipment status transition from '{current.value}' to '{target.value}'."
        )
    return target
