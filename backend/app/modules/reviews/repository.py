"""Async repository for product reviews, votes, reports, and moderation history."""

import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.orders.models import Order, OrderItem, OrderStatus, PaymentStatus
from app.modules.returns.models import ReturnItem, ReturnRequest, ReturnStatus
from app.modules.reviews.models import (
    ModerationStatus,
    ProductReview,
    ReportStatus,
    ReviewHelpfulVote,
    ReviewModerationHistory,
    ReviewReport,
)


class ReviewRepository:
    """Database access layer for reviews, votes, reports, and moderation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        review_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ProductReview | None:
        """Fetch a review by ID with images and moderation history."""
        stmt = (
            select(ProductReview)
            .options(
                selectinload(ProductReview.images),
                selectinload(ProductReview.moderation_history),
            )
            .where(ProductReview.id == review_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_public_by_id(self, review_id: uuid.UUID) -> ProductReview | None:
        """Fetch an approved, visible, non-deleted review."""
        stmt = (
            select(ProductReview)
            .options(selectinload(ProductReview.images))
            .where(
                ProductReview.id == review_id,
                ProductReview.moderation_status == ModerationStatus.APPROVED,
                ProductReview.is_visible.is_(True),
                ProductReview.is_deleted.is_(False),
            )
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_active_by_user_and_product(
        self,
        user_id: uuid.UUID,
        product_id: uuid.UUID,
    ) -> ProductReview | None:
        """Check if a user already has an active (non-deleted) review for this product."""
        stmt = select(ProductReview).where(
            ProductReview.user_id == user_id,
            ProductReview.product_id == product_id,
            ProductReview.is_deleted.is_(False),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_verified_purchase_order_item(
        self,
        user_id: uuid.UUID,
        product_id: uuid.UUID,
        *,
        order_item_id: uuid.UUID | None = None,
    ) -> uuid.UUID | None:
        """Find a delivered, non-fully-returned order item owned by the user."""
        conditions: list[Any] = [
            Order.user_id == user_id,
            OrderItem.product_id == product_id,
            Order.status == OrderStatus.DELIVERED,
            Order.payment_status.in_(
                [PaymentStatus.PAID, PaymentStatus.PARTIALLY_REFUNDED]
            ),
        ]
        if order_item_id is not None:
            conditions.append(OrderItem.id == order_item_id)

        stmt = (
            select(OrderItem)
            .join(Order, OrderItem.order_id == Order.id)
            .where(*conditions)
            .order_by(Order.created_at.desc())
        )
        candidates = list((await self._session.execute(stmt)).scalars().all())
        if not candidates:
            return None

        candidate_ids = [item.id for item in candidates]
        ret_stmt = (
            select(
                ReturnItem.order_item_id,
                func.coalesce(func.sum(ReturnItem.quantity_accepted), 0),
            )
            .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
            .where(
                ReturnItem.order_item_id.in_(candidate_ids),
                ReturnRequest.status.in_(
                    [
                        ReturnStatus.APPROVED_FOR_REFUND,
                        ReturnStatus.PARTIALLY_COMPLETED,
                        ReturnStatus.COMPLETED,
                    ]
                ),
            )
            .group_by(ReturnItem.order_item_id)
        )
        returned_map = {
            oi_id: int(qty) for oi_id, qty in (await self._session.execute(ret_stmt)).all()
        }

        for item in candidates:
            if returned_map.get(item.id, 0) < item.quantity:
                return item.id
        return None

    async def list_public_for_product(
        self,
        product_id: uuid.UUID,
        *,
        rating: int | None = None,
        verified_purchase: bool | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ProductReview], int]:
        """List approved, visible reviews for a product with pagination and sorting."""
        conditions: list[Any] = [
            ProductReview.product_id == product_id,
            ProductReview.moderation_status == ModerationStatus.APPROVED,
            ProductReview.is_visible.is_(True),
            ProductReview.is_deleted.is_(False),
        ]
        if rating is not None:
            conditions.append(ProductReview.rating == rating)
        if verified_purchase is not None:
            conditions.append(ProductReview.is_verified_purchase.is_(verified_purchase))

        total_stmt = select(func.count()).select_from(ProductReview).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        sort_col = {
            "created_at": ProductReview.created_at,
            "rating": ProductReview.rating,
            "helpful_count": ProductReview.helpful_count,
        }.get(sort_by, ProductReview.created_at)
        order_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()

        offset = (page - 1) * page_size
        stmt = (
            select(ProductReview)
            .options(selectinload(ProductReview.images))
            .where(*conditions)
            .order_by(order_expr, ProductReview.id.asc())
            .limit(page_size)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_admin(
        self,
        *,
        product_id: uuid.UUID | None = None,
        moderation_status: str | None = None,
        include_deleted: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ProductReview], int]:
        """List reviews for moderation staff."""
        conditions: list[Any] = []
        if product_id is not None:
            conditions.append(ProductReview.product_id == product_id)
        if moderation_status is not None:
            conditions.append(ProductReview.moderation_status == moderation_status)
        if not include_deleted:
            conditions.append(ProductReview.is_deleted.is_(False))

        total_stmt = select(func.count()).select_from(ProductReview).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        offset = (page - 1) * page_size
        stmt = (
            select(ProductReview)
            .options(
                selectinload(ProductReview.images),
                selectinload(ProductReview.moderation_history),
            )
            .where(*conditions)
            .order_by(ProductReview.created_at.desc())
            .limit(page_size)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def get_vote(
        self,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ReviewHelpfulVote | None:
        """Fetch an existing helpful/unhelpful vote."""
        stmt = select(ReviewHelpfulVote).where(
            ReviewHelpfulVote.review_id == review_id,
            ReviewHelpfulVote.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_pending_report(
        self,
        review_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ReviewReport | None:
        """Check whether a user already has a pending report on this review."""
        stmt = select(ReviewReport).where(
            ReviewReport.review_id == review_id,
            ReviewReport.reported_by == user_id,
            ReviewReport.status == ReportStatus.PENDING,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_report_by_id(
        self,
        report_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ReviewReport | None:
        """Fetch a review report by ID."""
        stmt = select(ReviewReport).where(ReviewReport.id == report_id)
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_reports(
        self,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ReviewReport], int]:
        """List review reports for admin investigation."""
        conditions: list[Any] = []
        if status is not None:
            conditions.append(ReviewReport.status == status)

        total_stmt = select(func.count()).select_from(ReviewReport).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        offset = (page - 1) * page_size
        stmt = (
            select(ReviewReport)
            .where(*conditions)
            .order_by(ReviewReport.created_at.desc())
            .limit(page_size)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().all())
        return items, total

    async def get_admin_summary(self) -> dict[str, Any]:
        """Compute moderation queue counts and overall approved rating average."""
        status_stmt = (
            select(ProductReview.moderation_status, func.count(ProductReview.id))
            .where(ProductReview.is_deleted.is_(False))
            .group_by(ProductReview.moderation_status)
        )
        counts = {str(st): int(cnt) for st, cnt in (await self._session.execute(status_stmt)).all()}

        pending_reports = int(
            (
                await self._session.execute(
                    select(func.count())
                    .select_from(ReviewReport)
                    .where(ReviewReport.status == ReportStatus.PENDING)
                )
            ).scalar_one()
        )

        avg_stmt = select(func.coalesce(func.avg(ProductReview.rating), 0)).where(
            ProductReview.moderation_status == ModerationStatus.APPROVED,
            ProductReview.is_visible.is_(True),
            ProductReview.is_deleted.is_(False),
        )
        avg_raw = (await self._session.execute(avg_stmt)).scalar_one()
        avg_dec = Decimal(str(avg_raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total = sum(counts.values())
        return {
            "total_reviews": total,
            "pending_reviews": counts.get(ModerationStatus.PENDING, 0),
            "approved_reviews": counts.get(ModerationStatus.APPROVED, 0),
            "rejected_reviews": counts.get(ModerationStatus.REJECTED, 0),
            "hidden_reviews": counts.get(ModerationStatus.HIDDEN, 0),
            "pending_reports": pending_reports,
            "average_rating": avg_dec,
        }

    async def add_review(self, review: ProductReview) -> ProductReview:
        """Persist a new ProductReview."""
        self._session.add(review)
        await self._session.flush()
        return review

    async def add_vote(self, vote: ReviewHelpfulVote) -> ReviewHelpfulVote:
        """Persist a new ReviewHelpfulVote."""
        self._session.add(vote)
        await self._session.flush()
        return vote

    async def delete_vote(self, vote: ReviewHelpfulVote) -> None:
        """Delete an existing ReviewHelpfulVote."""
        await self._session.delete(vote)
        await self._session.flush()

    async def add_report(self, report: ReviewReport) -> ReviewReport:
        """Persist a new ReviewReport."""
        self._session.add(report)
        await self._session.flush()
        return report

    async def add_moderation_history(
        self,
        entry: ReviewModerationHistory,
    ) -> ReviewModerationHistory:
        """Append an immutable ReviewModerationHistory entry."""
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def save(self, review: ProductReview) -> ProductReview:
        """Flush and refresh a ProductReview."""
        self._session.add(review)
        await self._session.flush()
        await self._session.refresh(review)
        return review

    async def save_report(self, report: ReviewReport) -> ReviewReport:
        """Flush and refresh a ReviewReport."""
        self._session.add(report)
        await self._session.flush()
        await self._session.refresh(report)
        return report
