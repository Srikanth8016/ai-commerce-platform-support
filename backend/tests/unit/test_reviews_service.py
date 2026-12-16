"""Unit tests for review moderation state machine, schemas, and service guards."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.products.models import Product, ProductStatus
from app.modules.reviews.models import ModerationStatus, ProductReview, VoteType
from app.modules.reviews.moderation import (
    ReviewPolicyConfig,
    validate_moderation_transition,
)
from app.modules.reviews.schemas import (
    ReviewCreateRequest,
    ReviewImageInput,
    ReviewVoteRequest,
)
from app.modules.reviews.service import ReviewService


def test_moderation_state_machine_transitions() -> None:
    """Valid moderation transitions succeed; invalid or duplicate ones raise ConflictError."""
    assert validate_moderation_transition(ModerationStatus.PENDING, ModerationStatus.APPROVED) == (
        ModerationStatus.APPROVED
    )
    assert validate_moderation_transition(ModerationStatus.APPROVED, ModerationStatus.HIDDEN) == (
        ModerationStatus.HIDDEN
    )
    assert validate_moderation_transition(ModerationStatus.HIDDEN, ModerationStatus.APPROVED) == (
        ModerationStatus.APPROVED
    )
    assert validate_moderation_transition(ModerationStatus.REJECTED, ModerationStatus.APPROVED) == (
        ModerationStatus.APPROVED
    )

    with pytest.raises(ConflictError):
        validate_moderation_transition(ModerationStatus.PENDING, ModerationStatus.PENDING)


def test_review_schema_validation_rating_and_image_urls() -> None:
    """Rating must be 1-5 and image URLs must use http/https."""
    with pytest.raises(ValidationError):
        ReviewCreateRequest(rating=6, title="Too high", comment="Invalid rating value")

    with pytest.raises(ValidationError):
        ReviewImageInput(image_url="javascript:alert(1)")

    valid = ReviewCreateRequest(
        rating=5,
        title="Great quality",
        comment="Works reliably every day.",
        images=[ReviewImageInput(image_url="https://cdn.example.com/rev1.jpg")],
    )
    assert valid.rating == 5
    assert len(valid.images) == 1


@pytest.mark.asyncio
async def test_submit_review_guards_product_duplicate_and_verified_policy() -> None:
    """Service checks product activity, duplicate reviews, and verified-purchase policy."""
    session = AsyncMock()
    product_id = uuid.uuid4()
    user_id = uuid.uuid4()

    service = ReviewService(
        session=session,
        policy=ReviewPolicyConfig(require_verified_purchase=True),
    )
    service._products.get_by_id = AsyncMock(return_value=None)  # type: ignore[method-assign]

    req = ReviewCreateRequest(rating=5, title="Nice", comment="Solid build quality.")
    with pytest.raises(NotFoundError):
        await service.submit_review(product_id=product_id, user_id=user_id, payload=req)

    active_product = Product(
        id=product_id,
        name="Widget",
        slug="widget",
        sku="W-1",
        status=ProductStatus.ACTIVE,
        is_active=True,
    )
    service._products.get_by_id = AsyncMock(return_value=active_product)  # type: ignore[method-assign]
    service._reviews.get_active_by_user_and_product = AsyncMock(  # type: ignore[method-assign]
        return_value=MagicMock(spec=ProductReview)
    )
    with pytest.raises(ConflictError, match="already submitted"):
        await service.submit_review(product_id=product_id, user_id=user_id, payload=req)

    service._reviews.get_active_by_user_and_product = AsyncMock(return_value=None)  # type: ignore[method-assign]
    service._reviews.find_verified_purchase_order_item = AsyncMock(return_value=None)  # type: ignore[method-assign]
    with pytest.raises(ConflictError, match="Only verified purchasers"):
        await service.submit_review(product_id=product_id, user_id=user_id, payload=req)


@pytest.mark.asyncio
async def test_vote_review_blocks_self_vote_and_duplicate_vote() -> None:
    """Authors cannot vote on own reviews and duplicate identical votes are rejected."""
    session = AsyncMock()
    author_id = uuid.uuid4()
    other_id = uuid.uuid4()
    review_id = uuid.uuid4()
    now = datetime.now(UTC)

    review = ProductReview(
        id=review_id,
        product_id=uuid.uuid4(),
        user_id=author_id,
        rating=5,
        title="Great",
        comment="Really good product.",
        moderation_status=ModerationStatus.APPROVED,
        is_visible=True,
        is_deleted=False,
        helpful_count=0,
        unhelpful_count=0,
        reported_count=0,
        created_at=now,
        updated_at=now,
    )

    service = ReviewService(session=session)
    service._reviews.get_by_id = AsyncMock(return_value=review)  # type: ignore[method-assign]

    with pytest.raises(ConflictError, match="own review"):
        await service.vote_review(
            review_id=review_id,
            user_id=author_id,
            payload=ReviewVoteRequest(vote_type=VoteType.HELPFUL),
        )

    existing_vote = MagicMock()
    existing_vote.vote_type = VoteType.HELPFUL.value
    service._reviews.get_vote = AsyncMock(return_value=existing_vote)  # type: ignore[method-assign]

    with pytest.raises(ConflictError, match="already submitted this vote"):
        await service.vote_review(
            review_id=review_id,
            user_id=other_id,
            payload=ReviewVoteRequest(vote_type=VoteType.HELPFUL),
        )
