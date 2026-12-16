"""Business logic for product reviews, verified purchases, votes, reports, and moderation."""

import math
import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.modules.products.models import ProductStatus
from app.modules.products.repository import ProductRepository
from app.modules.reviews.aggregation import RatingAggregationService
from app.modules.reviews.models import (
    ModerationStatus,
    ProductReview,
    ReportStatus,
    ReviewHelpfulVote,
    ReviewImage,
    ReviewModerationHistory,
    ReviewReport,
    VoteType,
)
from app.modules.reviews.moderation import ReviewPolicyConfig, validate_moderation_transition
from app.modules.reviews.repository import ReviewRepository
from app.modules.reviews.schemas import (
    AdminReviewListResponse,
    AdminReviewResponse,
    AdminReviewSummaryResponse,
    CustomerReviewResponse,
    ProductRatingSummaryResponse,
    PublicReviewListResponse,
    PublicReviewResponse,
    ReviewApproveRequest,
    ReviewCreateRequest,
    ReviewModerationReasonRequest,
    ReviewReportCreateRequest,
    ReviewReportListResponse,
    ReviewReportResolveRequest,
    ReviewReportResponse,
    ReviewUpdateRequest,
    ReviewVoteRequest,
)

logger = get_logger(__name__)


class ReviewService:
    """Orchestrates customer reviews, moderation, voting, reporting, and aggregation."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        policy: ReviewPolicyConfig | None = None,
    ) -> None:
        self._session = session
        self._policy = policy or ReviewPolicyConfig()
        self._reviews = ReviewRepository(session)
        self._products = ProductRepository(session)
        self._aggregation = RatingAggregationService(session)

    async def submit_review(
        self,
        *,
        product_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: ReviewCreateRequest,
    ) -> CustomerReviewResponse:
        """Submit a customer review with backend verified-purchase validation."""
        product = await self._products.get_by_id(product_id)
        if (
            product is None
            or product.status != ProductStatus.ACTIVE
            or not product.is_active
        ):
            raise NotFoundError("Product not found.")

        existing = await self._reviews.get_active_by_user_and_product(user_id, product_id)
        if existing is not None:
            raise ConflictError("You have already submitted an active review for this product.")

        if len(payload.images) > self._policy.max_images_per_review:
            raise BadRequestError(
                f"Maximum {self._policy.max_images_per_review} images allowed per review."
            )

        verified_order_item_id = await self._reviews.find_verified_purchase_order_item(
            user_id,
            product_id,
            order_item_id=payload.order_item_id,
        )
        if payload.order_item_id is not None and verified_order_item_id is None:
            raise BadRequestError(
                "Provided order_item_id is not an eligible delivered purchase for this product."
            )

        is_verified = verified_order_item_id is not None
        if not is_verified and (
            self._policy.require_verified_purchase or not self._policy.allow_unverified_reviews
        ):
            raise ConflictError(
                "Only verified purchasers with a delivered order may review this product."
            )

        initial_status = self._policy.default_moderation_status
        is_visible = initial_status == ModerationStatus.APPROVED

        review = ProductReview(
            product_id=product_id,
            user_id=user_id,
            order_item_id=verified_order_item_id,
            rating=payload.rating,
            title=payload.title.strip(),
            comment=payload.comment.strip(),
            is_verified_purchase=is_verified,
            moderation_status=initial_status.value,
            is_visible=is_visible,
            images=[
                ReviewImage(
                    image_url=img.image_url,
                    storage_key=img.storage_key,
                    alt_text=img.alt_text,
                    file_size_bytes=img.file_size_bytes,
                    display_order=img.display_order,
                )
                for img in payload.images
            ],
            moderation_history=[
                ReviewModerationHistory(
                    previous_status=None,
                    new_status=initial_status.value,
                    reason="Review submitted",
                    changed_by=user_id,
                )
            ],
        )

        try:
            async with self._session.begin_nested():
                await self._reviews.add_review(review)
        except IntegrityError as exc:
            raise ConflictError(
                "You have already submitted an active review for this product."
            ) from exc

        await self._session.commit()
        created = await self._reviews.get_by_id(review.id)
        if created is None:
            raise NotFoundError("Review not found after creation.")
        logger.info(
            "reviews.submitted",
            review_id=str(created.id),
            product_id=str(product_id),
            is_verified_purchase=is_verified,
        )
        return CustomerReviewResponse.model_validate(created)

    async def update_own_review(
        self,
        *,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: ReviewUpdateRequest,
    ) -> CustomerReviewResponse:
        """Update customer's own review and return it to moderation queue if edited."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if review is None or review.is_deleted or review.user_id != user_id:
            raise NotFoundError("Review not found.")

        if payload.rating is not None:
            review.rating = payload.rating
        if payload.title is not None:
            review.title = payload.title.strip()
        if payload.comment is not None:
            review.comment = payload.comment.strip()

        prev_status = review.moderation_status
        target_status = self._policy.default_moderation_status
        review.moderation_status = target_status.value
        review.is_visible = target_status == ModerationStatus.APPROVED

        await self._reviews.add_moderation_history(
            ReviewModerationHistory(
                review_id=review.id,
                previous_status=prev_status,
                new_status=target_status.value,
                reason="Review edited by author",
                changed_by=user_id,
            )
        )
        await self._reviews.save(review)
        await self._session.commit()
        reloaded = await self._reviews.get_by_id(review.id)
        if reloaded is None:
            raise NotFoundError("Review not found after update.")
        return CustomerReviewResponse.model_validate(reloaded)

    async def delete_own_review(
        self,
        *,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        """Soft-delete customer's own review while preserving moderation audit history."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if review is None or review.is_deleted or review.user_id != user_id:
            raise NotFoundError("Review not found.")

        review.is_deleted = True
        review.is_visible = False
        await self._reviews.add_moderation_history(
            ReviewModerationHistory(
                review_id=review.id,
                previous_status=review.moderation_status,
                new_status=review.moderation_status,
                reason="Soft-deleted by author",
                changed_by=user_id,
            )
        )
        await self._reviews.save(review)
        await self._session.commit()

    async def vote_review(
        self,
        *,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: ReviewVoteRequest,
    ) -> PublicReviewResponse:
        """Submit or change a helpful/unhelpful vote on a public review."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if (
            review is None
            or review.is_deleted
            or not review.is_visible
            or review.moderation_status != ModerationStatus.APPROVED
        ):
            raise NotFoundError("Review not found.")

        if review.user_id == user_id:
            raise ConflictError("You cannot vote on your own review.")

        existing = await self._reviews.get_vote(review_id, user_id, for_update=True)
        if existing is not None:
            if existing.vote_type == payload.vote_type.value:
                raise ConflictError("You have already submitted this vote on the review.")
            if existing.vote_type == VoteType.HELPFUL:
                review.helpful_count = max(0, review.helpful_count - 1)
                review.unhelpful_count += 1
            else:
                review.unhelpful_count = max(0, review.unhelpful_count - 1)
                review.helpful_count += 1
            existing.vote_type = payload.vote_type.value
        else:
            vote = ReviewHelpfulVote(
                review_id=review_id,
                user_id=user_id,
                vote_type=payload.vote_type.value,
            )
            try:
                async with self._session.begin_nested():
                    await self._reviews.add_vote(vote)
            except IntegrityError as exc:
                raise ConflictError("Duplicate vote detected for this review.") from exc
            if payload.vote_type == VoteType.HELPFUL:
                review.helpful_count += 1
            else:
                review.unhelpful_count += 1

        await self._reviews.save(review)
        await self._session.commit()
        reloaded = await self._reviews.get_by_id(review.id)
        if reloaded is None:
            raise NotFoundError("Review not found after vote.")
        return PublicReviewResponse.model_validate(reloaded)

    async def remove_vote(
        self,
        *,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PublicReviewResponse:
        """Remove a user's existing vote on a review."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if review is None or review.is_deleted or not review.is_visible:
            raise NotFoundError("Review not found.")

        vote = await self._reviews.get_vote(review_id, user_id, for_update=True)
        if vote is None:
            raise NotFoundError("Vote not found.")

        if vote.vote_type == VoteType.HELPFUL:
            review.helpful_count = max(0, review.helpful_count - 1)
        else:
            review.unhelpful_count = max(0, review.unhelpful_count - 1)

        await self._reviews.delete_vote(vote)
        await self._reviews.save(review)
        await self._session.commit()
        reloaded = await self._reviews.get_by_id(review.id)
        if reloaded is None:
            raise NotFoundError("Review not found after vote removal.")
        return PublicReviewResponse.model_validate(reloaded)

    async def report_review(
        self,
        *,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: ReviewReportCreateRequest,
    ) -> ReviewReportResponse:
        """Flag a public review for admin investigation without auto-hiding it."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if (
            review is None
            or review.is_deleted
            or not review.is_visible
            or review.moderation_status != ModerationStatus.APPROVED
        ):
            raise NotFoundError("Review not found.")

        if review.user_id == user_id:
            raise ConflictError("You cannot report your own review.")

        existing = await self._reviews.get_pending_report(review_id, user_id)
        if existing is not None:
            raise ConflictError("You already have a pending report for this review.")

        report = ReviewReport(
            review_id=review_id,
            reported_by=user_id,
            reason=payload.reason.value,
            description=payload.description.strip() if payload.description else None,
            status=ReportStatus.PENDING,
        )
        try:
            async with self._session.begin_nested():
                await self._reviews.add_report(report)
        except IntegrityError as exc:
            raise ConflictError("You already have a pending report for this review.") from exc

        review.reported_count += 1
        await self._reviews.save(review)
        await self._session.commit()
        return ReviewReportResponse.model_validate(report)

    async def list_public_reviews(
        self,
        *,
        product_id: uuid.UUID,
        rating: int | None = None,
        verified_purchase: bool | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PublicReviewListResponse:
        """List approved, visible reviews for a product."""
        items, total = await self._reviews.list_public_for_product(
            product_id,
            rating=rating,
            verified_purchase=verified_purchase,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PublicReviewListResponse(
            items=[PublicReviewResponse.model_validate(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def get_public_review(self, *, review_id: uuid.UUID) -> PublicReviewResponse:
        """Retrieve a single approved, visible review."""
        review = await self._reviews.get_public_by_id(review_id)
        if review is None:
            raise NotFoundError("Review not found.")
        return PublicReviewResponse.model_validate(review)

    async def get_product_rating_summary(
        self,
        *,
        product_id: uuid.UUID,
    ) -> ProductRatingSummaryResponse:
        """Compute SQL rating distribution for a product."""
        summary = await self._aggregation.get_product_rating_summary(product_id)
        return ProductRatingSummaryResponse(
            product_id=summary.product_id,
            average_rating=summary.average_rating,
            total_reviews=summary.total_reviews,
            verified_purchase_count=summary.verified_purchase_count,
            five_star_count=summary.five_star_count,
            four_star_count=summary.four_star_count,
            three_star_count=summary.three_star_count,
            two_star_count=summary.two_star_count,
            one_star_count=summary.one_star_count,
            five_star_pct=summary.five_star_pct,
            four_star_pct=summary.four_star_pct,
            three_star_pct=summary.three_star_pct,
            two_star_pct=summary.two_star_pct,
            one_star_pct=summary.one_star_pct,
        )

    async def list_admin_reviews(
        self,
        *,
        product_id: uuid.UUID | None = None,
        moderation_status: ModerationStatus | None = None,
        include_deleted: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminReviewListResponse:
        """List reviews for staff moderation."""
        items, total = await self._reviews.list_admin(
            product_id=product_id,
            moderation_status=(
                moderation_status.value if moderation_status is not None else None
            ),
            include_deleted=include_deleted,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return AdminReviewListResponse(
            items=[AdminReviewResponse.model_validate(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def get_admin_review(self, *, review_id: uuid.UUID) -> AdminReviewResponse:
        """Fetch full review details for staff."""
        review = await self._reviews.get_by_id(review_id)
        if review is None:
            raise NotFoundError("Review not found.")
        return AdminReviewResponse.model_validate(review)

    async def moderate_review(
        self,
        *,
        review_id: uuid.UUID,
        actor_id: uuid.UUID,
        target_status: ModerationStatus,
        reason: str | None,
        notes: str | None,
    ) -> AdminReviewResponse:
        """Transition a review's moderation status and record append-only audit history."""
        review = await self._reviews.get_by_id(review_id, for_update=True)
        if review is None:
            raise NotFoundError("Review not found.")
        if review.is_deleted and target_status == ModerationStatus.APPROVED:
            raise ConflictError("Soft-deleted reviews cannot be restored to public visibility.")

        target = validate_moderation_transition(review.moderation_status, target_status)
        prev = review.moderation_status
        review.moderation_status = target.value
        review.is_visible = target == ModerationStatus.APPROVED and not review.is_deleted

        await self._reviews.add_moderation_history(
            ReviewModerationHistory(
                review_id=review.id,
                previous_status=prev,
                new_status=target.value,
                reason=reason,
                notes=notes,
                changed_by=actor_id,
            )
        )
        await self._reviews.save(review)
        await self._session.commit()
        reloaded = await self._reviews.get_by_id(review.id)
        if reloaded is None:
            raise NotFoundError("Review not found after moderation.")
        return AdminReviewResponse.model_validate(reloaded)

    async def approve_review(
        self,
        *,
        review_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReviewApproveRequest,
    ) -> AdminReviewResponse:
        """Approve or restore a review."""
        return await self.moderate_review(
            review_id=review_id,
            actor_id=actor_id,
            target_status=ModerationStatus.APPROVED,
            reason=payload.reason or "Approved by moderator",
            notes=payload.notes,
        )

    async def reject_review(
        self,
        *,
        review_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReviewModerationReasonRequest,
    ) -> AdminReviewResponse:
        """Reject a review with a mandatory reason."""
        return await self.moderate_review(
            review_id=review_id,
            actor_id=actor_id,
            target_status=ModerationStatus.REJECTED,
            reason=payload.reason,
            notes=payload.notes,
        )

    async def hide_review(
        self,
        *,
        review_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReviewModerationReasonRequest,
    ) -> AdminReviewResponse:
        """Hide an approved review from public visibility."""
        return await self.moderate_review(
            review_id=review_id,
            actor_id=actor_id,
            target_status=ModerationStatus.HIDDEN,
            reason=payload.reason,
            notes=payload.notes,
        )

    async def list_reports(
        self,
        *,
        status: ReportStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ReviewReportListResponse:
        """List review reports for admin investigation."""
        items, total = await self._reviews.list_reports(
            status=status.value if status is not None else None,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return ReviewReportListResponse(
            items=[ReviewReportResponse.model_validate(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def resolve_report(
        self,
        *,
        report_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ReviewReportResolveRequest,
    ) -> ReviewReportResponse:
        """Resolve or dismiss a review report."""
        if payload.status == ReportStatus.PENDING:
            raise BadRequestError("Resolution status cannot be 'pending'.")

        report = await self._reviews.get_report_by_id(report_id, for_update=True)
        if report is None:
            raise NotFoundError("Review report not found.")
        if report.status != ReportStatus.PENDING:
            raise ConflictError("Review report has already been resolved.")

        report.status = payload.status.value
        report.reviewed_by = actor_id
        report.reviewed_at = datetime.now(UTC)
        report.resolution_notes = payload.resolution_notes
        await self._reviews.save_report(report)
        await self._session.commit()
        return ReviewReportResponse.model_validate(report)

    async def get_admin_summary(self) -> AdminReviewSummaryResponse:
        """Return moderation queue and overall rating summary."""
        summary = await self._reviews.get_admin_summary()
        return AdminReviewSummaryResponse(**summary)
