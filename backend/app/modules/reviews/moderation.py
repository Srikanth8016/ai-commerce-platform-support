"""Review moderation state machine, policy config, and future AI advisor protocol."""

from dataclasses import dataclass
from typing import Protocol

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.reviews.models import ModerationStatus

ALLOWED_MODERATION_TRANSITIONS: dict[ModerationStatus, frozenset[ModerationStatus]] = {
    ModerationStatus.PENDING: frozenset(
        {
            ModerationStatus.APPROVED,
            ModerationStatus.REJECTED,
            ModerationStatus.HIDDEN,
        }
    ),
    ModerationStatus.APPROVED: frozenset(
        {
            ModerationStatus.HIDDEN,
            ModerationStatus.REJECTED,
        }
    ),
    ModerationStatus.REJECTED: frozenset(
        {
            ModerationStatus.APPROVED,
            ModerationStatus.PENDING,
        }
    ),
    ModerationStatus.HIDDEN: frozenset(
        {
            ModerationStatus.APPROVED,
            ModerationStatus.REJECTED,
        }
    ),
}


@dataclass(frozen=True, slots=True)
class ReviewPolicyConfig:
    """Configurable review submission and moderation policy."""

    default_moderation_status: ModerationStatus = ModerationStatus.PENDING
    require_verified_purchase: bool = False
    allow_unverified_reviews: bool = True
    max_images_per_review: int = 5
    max_image_size_bytes: int = 5 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class AIModerationSuggestion:
    """Advisory output from a future AI moderation model (human admin decides)."""

    suggested_status: ModerationStatus
    confidence: float
    rationale: str


class AIModerationAdvisor(Protocol):
    """Protocol for future AI-assisted review moderation (advisory only)."""

    async def evaluate_review(
        self,
        *,
        title: str,
        comment: str,
        rating: int,
    ) -> AIModerationSuggestion:
        """Return a non-binding moderation suggestion for human review."""


def parse_moderation_status(value: str | ModerationStatus) -> ModerationStatus:
    """Parse a raw status string into ModerationStatus or raise BadRequestError."""
    if isinstance(value, ModerationStatus):
        return value
    try:
        return ModerationStatus(value)
    except ValueError as exc:
        raise BadRequestError(f"Unsupported moderation status: '{value}'.") from exc


def validate_moderation_transition(
    current_status: str | ModerationStatus,
    target_status: str | ModerationStatus,
) -> ModerationStatus:
    """Validate a review moderation transition against ALLOWED_MODERATION_TRANSITIONS."""
    current = parse_moderation_status(current_status)
    target = parse_moderation_status(target_status)

    if current == target:
        raise ConflictError(f"Review is already in '{target.value}' moderation status.")

    allowed = ALLOWED_MODERATION_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid moderation transition from '{current.value}' to '{target.value}'."
        )
    return target
