"""SQL-based product rating aggregation (never loads all reviews into memory)."""

import uuid
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reviews.models import ModerationStatus, ProductReview

CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class ProductRatingBrief:
    """Lightweight rating summary for product catalog listings/details."""

    average_rating: Decimal
    total_reviews: int


@dataclass(frozen=True, slots=True)
class RatingDistributionSummary:
    """Full SQL-computed product rating summary and star distribution."""

    product_id: uuid.UUID
    average_rating: Decimal
    total_reviews: int
    verified_purchase_count: int
    five_star_count: int
    four_star_count: int
    three_star_count: int
    two_star_count: int
    one_star_count: int
    five_star_pct: Decimal
    four_star_pct: Decimal
    three_star_pct: Decimal
    two_star_pct: Decimal
    one_star_pct: Decimal


def _pct(count: int, total: int) -> Decimal:
    if total <= 0:
        return Decimal("0.00")
    return ((Decimal(count) * Decimal("100")) / Decimal(total)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )


class RatingAggregationService:
    """Computes accurate SQL rating aggregates for public approved reviews."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_product_rating_summary(
        self,
        product_id: uuid.UUID,
    ) -> RatingDistributionSummary:
        """Aggregate rating distribution in PostgreSQL for one product."""
        stmt = select(
            func.count(ProductReview.id),
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.coalesce(
                func.sum(case((ProductReview.is_verified_purchase.is_(True), 1), else_=0)),
                0,
            ),
            func.coalesce(func.sum(case((ProductReview.rating == 5, 1), else_=0)), 0),
            func.coalesce(func.sum(case((ProductReview.rating == 4, 1), else_=0)), 0),
            func.coalesce(func.sum(case((ProductReview.rating == 3, 1), else_=0)), 0),
            func.coalesce(func.sum(case((ProductReview.rating == 2, 1), else_=0)), 0),
            func.coalesce(func.sum(case((ProductReview.rating == 1, 1), else_=0)), 0),
        ).where(
            ProductReview.product_id == product_id,
            ProductReview.moderation_status == ModerationStatus.APPROVED,
            ProductReview.is_visible.is_(True),
            ProductReview.is_deleted.is_(False),
        )
        row = (await self._session.execute(stmt)).one()
        total = int(row[0])
        avg = (
            Decimal(str(row[1])).quantize(CENT, rounding=ROUND_HALF_UP)
            if total > 0
            else Decimal("0.00")
        )
        verified = int(row[2])
        c5, c4, c3, c2, c1 = int(row[3]), int(row[4]), int(row[5]), int(row[6]), int(row[7])

        return RatingDistributionSummary(
            product_id=product_id,
            average_rating=avg,
            total_reviews=total,
            verified_purchase_count=verified,
            five_star_count=c5,
            four_star_count=c4,
            three_star_count=c3,
            two_star_count=c2,
            one_star_count=c1,
            five_star_pct=_pct(c5, total),
            four_star_pct=_pct(c4, total),
            three_star_pct=_pct(c3, total),
            two_star_pct=_pct(c2, total),
            one_star_pct=_pct(c1, total),
        )

    async def get_bulk_product_briefs(
        self,
        product_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, ProductRatingBrief]:
        """Batch-fetch average rating and total review count for multiple products."""
        if not product_ids:
            return {}
        stmt = (
            select(
                ProductReview.product_id,
                func.count(ProductReview.id),
                func.coalesce(func.avg(ProductReview.rating), 0),
            )
            .where(
                ProductReview.product_id.in_(product_ids),
                ProductReview.moderation_status == ModerationStatus.APPROVED,
                ProductReview.is_visible.is_(True),
                ProductReview.is_deleted.is_(False),
            )
            .group_by(ProductReview.product_id)
        )
        rows = (await self._session.execute(stmt)).all()
        result: dict[uuid.UUID, ProductRatingBrief] = {}
        for prod_id, cnt, avg in rows:
            total = int(cnt)
            avg_dec = (
                Decimal(str(avg)).quantize(CENT, rounding=ROUND_HALF_UP)
                if total > 0
                else Decimal("0.00")
            )
            result[prod_id] = ProductRatingBrief(
                average_rating=avg_dec,
                total_reviews=total,
            )
        return result
