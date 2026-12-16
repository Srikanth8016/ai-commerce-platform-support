"""Centralized payment status state machine and transition validation."""

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.payments.models import PaymentStatus

ALLOWED_PAYMENT_TRANSITIONS: dict[PaymentStatus, frozenset[PaymentStatus]] = {
    PaymentStatus.CREATED: frozenset({PaymentStatus.PENDING}),
    PaymentStatus.PENDING: frozenset(
        {
            PaymentStatus.REQUIRES_ACTION,
            PaymentStatus.AUTHORIZED,
            PaymentStatus.CAPTURED,
            PaymentStatus.FAILED,
            PaymentStatus.CANCELLED,
        }
    ),
    PaymentStatus.REQUIRES_ACTION: frozenset(
        {
            PaymentStatus.PENDING,
            PaymentStatus.AUTHORIZED,
            PaymentStatus.CAPTURED,
            PaymentStatus.FAILED,
            PaymentStatus.CANCELLED,
        }
    ),
    PaymentStatus.AUTHORIZED: frozenset(
        {
            PaymentStatus.CAPTURED,
            PaymentStatus.CANCELLED,
            PaymentStatus.FAILED,
        }
    ),
    PaymentStatus.CAPTURED: frozenset(
        {
            PaymentStatus.PARTIALLY_REFUNDED,
            PaymentStatus.REFUNDED,
        }
    ),
    PaymentStatus.PARTIALLY_REFUNDED: frozenset({PaymentStatus.REFUNDED}),
    PaymentStatus.FAILED: frozenset(),
    PaymentStatus.CANCELLED: frozenset(),
    PaymentStatus.REFUNDED: frozenset(),
}

SUCCESSFUL_PAYMENT_STATUSES: frozenset[PaymentStatus] = frozenset(
    {
        PaymentStatus.CAPTURED,
        PaymentStatus.PARTIALLY_REFUNDED,
        PaymentStatus.REFUNDED,
    }
)


def parse_payment_status(value: str | PaymentStatus) -> PaymentStatus:
    """Parse a status string into PaymentStatus or raise BadRequestError."""
    if isinstance(value, PaymentStatus):
        return value
    try:
        return PaymentStatus(value)
    except ValueError as exc:
        raise BadRequestError(f"Unsupported payment status: '{value}'.") from exc


def validate_payment_transition(
    current_status: str | PaymentStatus,
    target_status: str | PaymentStatus,
) -> PaymentStatus:
    """Validate a payment state transition against ALLOWED_PAYMENT_TRANSITIONS."""
    current = parse_payment_status(current_status)
    target = parse_payment_status(target_status)

    if current == target:
        raise ConflictError(f"Payment is already in '{target.value}' status.")

    allowed = ALLOWED_PAYMENT_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid payment status transition from '{current.value}' to '{target.value}'."
        )
    return target


def is_successful_payment_status(status: str | PaymentStatus) -> bool:
    """Return True if payment has already been captured or refunded."""
    return parse_payment_status(status) in SUCCESSFUL_PAYMENT_STATUSES
