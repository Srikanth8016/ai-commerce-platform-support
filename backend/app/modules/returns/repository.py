"""Async repository for return policies, return requests, items, and status history."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.categories.models import Category
from app.modules.products.models import Product, ProductCategory
from app.modules.returns.models import (
    ReturnItem,
    ReturnPolicy,
    ReturnRequest,
    ReturnStatus,
    ReturnStatusHistory,
)


class ReturnRepository:
    """Database access layer for returns and policy rules."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active_policy(self, code: str = "default") -> ReturnPolicy | None:
        """Fetch an active ReturnPolicy by code."""
        stmt = select(ReturnPolicy).where(
            ReturnPolicy.code == code,
            ReturnPolicy.is_active.is_(True),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id(
        self,
        return_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ReturnRequest | None:
        """Fetch a return request by ID with items and status history."""
        stmt = (
            select(ReturnRequest)
            .options(
                selectinload(ReturnRequest.items),
                selectinload(ReturnRequest.status_history),
            )
            .where(ReturnRequest.id == return_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        return_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> ReturnRequest | None:
        """Fetch a return request owned by a specific customer."""
        stmt = (
            select(ReturnRequest)
            .options(
                selectinload(ReturnRequest.items),
                selectinload(ReturnRequest.status_history),
            )
            .where(ReturnRequest.id == return_id, ReturnRequest.user_id == user_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ReturnRequest], int]:
        """List paginated return requests belonging to a customer."""
        conditions: list[Any] = [ReturnRequest.user_id == user_id]
        if status is not None:
            conditions.append(ReturnRequest.status == status)

        total_stmt = select(func.count()).select_from(ReturnRequest).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(ReturnRequest)
            .options(
                selectinload(ReturnRequest.items),
                selectinload(ReturnRequest.status_history),
            )
            .where(*conditions)
            .order_by(ReturnRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_admin(
        self,
        *,
        order_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ReturnRequest], int]:
        """List paginated return requests for authorized staff."""
        conditions: list[Any] = []
        if order_id is not None:
            conditions.append(ReturnRequest.order_id == order_id)
        if user_id is not None:
            conditions.append(ReturnRequest.user_id == user_id)
        if status is not None:
            conditions.append(ReturnRequest.status == status)

        total_stmt = select(func.count()).select_from(ReturnRequest).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(ReturnRequest)
            .options(
                selectinload(ReturnRequest.items),
                selectinload(ReturnRequest.status_history),
            )
            .where(*conditions)
            .order_by(ReturnRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def get_returned_quantities_for_order(
        self,
        order_id: uuid.UUID,
    ) -> dict[uuid.UUID, int]:
        """Sum active/completed returned quantities per order_item_id."""
        stmt = (
            select(
                ReturnItem.order_item_id,
                func.coalesce(func.sum(ReturnItem.quantity_requested), 0),
            )
            .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
            .where(
                ReturnRequest.order_id == order_id,
                ReturnRequest.status.notin_(
                    [ReturnStatus.REJECTED, ReturnStatus.CANCELLED]
                ),
            )
            .group_by(ReturnItem.order_item_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {order_item_id: int(qty) for order_item_id, qty in rows}

    async def get_products_with_categories(
        self,
        product_ids: list[uuid.UUID],
    ) -> tuple[dict[uuid.UUID, Product], dict[uuid.UUID, set[str]]]:
        """Load products and their category slugs for return policy checks."""
        if not product_ids:
            return {}, {}
        prod_stmt = select(Product).where(Product.id.in_(product_ids))
        products = list((await self._session.execute(prod_stmt)).scalars().all())

        cat_stmt = (
            select(ProductCategory.product_id, Category.slug)
            .join(Category, ProductCategory.category_id == Category.id)
            .where(ProductCategory.product_id.in_(product_ids))
        )
        cat_rows = (await self._session.execute(cat_stmt)).all()
        slugs_by_product: dict[uuid.UUID, set[str]] = {}
        for prod_id, slug in cat_rows:
            slugs_by_product.setdefault(prod_id, set()).add(str(slug))

        return {p.id: p for p in products}, slugs_by_product

    async def list_stale_requested_returns(
        self,
        cutoff: datetime,
        *,
        limit: int = 100,
    ) -> list[ReturnRequest]:
        """Find stale requested/approved returns older than cutoff."""
        stmt = (
            select(ReturnRequest)
            .where(
                ReturnRequest.status.in_([ReturnStatus.REQUESTED, ReturnStatus.APPROVED]),
                ReturnRequest.updated_at < cutoff,
            )
            .order_by(ReturnRequest.updated_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_return_request(self, req: ReturnRequest) -> ReturnRequest:
        """Persist a new ReturnRequest with items and initial history."""
        self._session.add(req)
        await self._session.flush()
        return req

    async def add_status_history(self, entry: ReturnStatusHistory) -> ReturnStatusHistory:
        """Append an immutable ReturnStatusHistory entry."""
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def save(self, req: ReturnRequest) -> ReturnRequest:
        """Flush and refresh a ReturnRequest."""
        self._session.add(req)
        await self._session.flush()
        await self._session.refresh(req)
        return req
