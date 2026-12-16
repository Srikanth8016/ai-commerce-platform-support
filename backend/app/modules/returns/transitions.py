"""Centralized return request state machine and transition validation."""

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.returns.models import ReturnItemCondition, ReturnStatus

ALLOWED_RETURN_TRANSITIONS: dict[ReturnStatus, frozenset[ReturnStatus]] = {
    ReturnStatus.REQUESTED: frozenset(
        {
            ReturnStatus.APPROVED,
            ReturnStatus.REJECTED,
            ReturnStatus.CANCELLED,
        }
    ),
    ReturnStatus.APPROVED: frozenset(
        {
            ReturnStatus.IN_TRANSIT,
            ReturnStatus.RECEIVED,
            ReturnStatus.CANCELLED,
        }
    ),
    ReturnStatus.IN_TRANSIT: frozenset(
        {
            ReturnStatus.RECEIVED,
            ReturnStatus.CANCELLED,
        }
    ),
    ReturnStatus.RECEIVED: frozenset({ReturnStatus.INSPECTING}),
    ReturnStatus.INSPECTING: frozenset(
        {
            ReturnStatus.APPROVED_FOR_REFUND,
            ReturnStatus.PARTIALLY_COMPLETED,
            ReturnStatus.COMPLETED,
            ReturnStatus.REJECTED,
        }
    ),
    ReturnStatus.APPROVED_FOR_REFUND: frozenset(
        {
            ReturnStatus.PARTIALLY_COMPLETED,
            ReturnStatus.COMPLETED,
        }
    ),
    ReturnStatus.PARTIALLY_COMPLETED: frozenset({ReturnStatus.COMPLETED}),
    ReturnStatus.REJECTED: frozenset(),
    ReturnStatus.COMPLETED: frozenset(),
    ReturnStatus.CANCELLED: frozenset(),
}

CUSTOMER_CANCELLABLE_RETURN_STATUSES: frozenset[ReturnStatus] = frozenset(
    {
        ReturnStatus.REQUESTED,
        ReturnStatus.APPROVED,
    }
)

RESTOCKABLE_CONDITIONS: frozenset[ReturnItemCondition] = frozenset(
    {
        ReturnItemCondition.UNOPENED,
        ReturnItemCondition.SELLABLE,
    }
)


def parse_return_status(value: str | ReturnStatus) -> ReturnStatus:
    """Parse a raw status string into ReturnStatus or raise BadRequestError."""
    if isinstance(value, ReturnStatus):
        return value
    try:
        return ReturnStatus(value)
    except ValueError as exc:
        raise BadRequestError(f"Unsupported return status: '{value}'.") from exc


def validate_return_transition(
    current_status: str | ReturnStatus,
    target_status: str | ReturnStatus,
) -> ReturnStatus:
    """Validate a return request transition against ALLOWED_RETURN_TRANSITIONS."""
    current = parse_return_status(current_status)
    target = parse_return_status(target_status)

    if current == target:
        raise ConflictError(f"Return request is already in '{target.value}' status.")

    allowed = ALLOWED_RETURN_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid return status transition from '{current.value}' to '{target.value}'."
        )
    return target
