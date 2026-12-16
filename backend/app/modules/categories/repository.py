"""Async SQLAlchemy repository for Category queries and persistence."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category
from app.modules.products.models import ProductCategory


class CategoryRepository:
    """Database access operations for Category entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, category_id: uuid.UUID) -> Category | None:
        """Fetch a single category by UUID."""
        stmt = select(Category).where(Category.id == category_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Category | None:
        """Fetch a single category by unique slug."""
        stmt = select(Category).where(Category.slug == slug)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_categories(self, *, active_only: bool = True) -> list[Category]:
        """List categories ordered by display_order and name."""
        stmt = select(Category)
        if active_only:
            stmt = stmt.where(Category.is_active.is_(True))
        stmt = stmt.order_by(Category.display_order.asc(), Category.name.asc())
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_existing_ids(self, category_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        """Return the subset of category UUIDs that exist in the database."""
        if not category_ids:
            return set()
        stmt = select(Category.id).where(Category.id.in_(category_ids))
        result = await self._session.execute(stmt)
        return set(result.scalars().all())

    async def create(
        self,
        *,
        name: str,
        slug: str,
        description: str | None,
        parent_id: uuid.UUID | None,
        image_url: str | None,
        is_active: bool,
        display_order: int,
    ) -> Category:
        """Persist a new category and refresh server-generated fields."""
        category = Category(
            name=name.strip(),
            slug=slug,
            description=description,
            parent_id=parent_id,
            image_url=image_url,
            is_active=is_active,
            display_order=display_order,
        )
        self._session.add(category)
        await self._session.flush()
        await self._session.refresh(category)
        return category

    async def save(self, category: Category) -> Category:
        """Flush and refresh an updated category."""
        await self._session.flush()
        await self._session.refresh(category)
        return category

    async def has_products(self, category_id: uuid.UUID) -> bool:
        """Check whether any products are linked to this category."""
        stmt = (
            select(func.count())
            .select_from(ProductCategory)
            .where(ProductCategory.category_id == category_id)
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one()) > 0

    async def has_children(self, category_id: uuid.UUID) -> bool:
        """Check whether this category has any child categories."""
        stmt = (
            select(func.count())
            .select_from(Category)
            .where(Category.parent_id == category_id)
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one()) > 0

    async def delete(self, category: Category) -> None:
        """Permanently delete a category record."""
        await self._session.delete(category)
        await self._session.flush()
