"""Async SQLAlchemy repository for products, categories, images, and variants."""

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import asc, delete, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.products.models import (
    Product,
    ProductCategory,
    ProductImage,
    ProductStatus,
    ProductVariant,
)
from app.modules.products.schemas import ProductFilter


class ProductRepository:
    """Database access operations for Product and related catalog entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _base_load_options(self) -> tuple[Any, ...]:
        return (
            selectinload(Product.images),
            selectinload(Product.variants),
            selectinload(Product.category_links),
        )

    async def get_by_id(self, product_id: uuid.UUID) -> Product | None:
        """Fetch a product by UUID with images, variants, and category links."""
        stmt = (
            select(Product)
            .where(Product.id == product_id)
            .options(*self._base_load_options())
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Product | None:
        """Fetch a product by unique slug."""
        stmt = (
            select(Product)
            .where(Product.slug == slug)
            .options(*self._base_load_options())
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_sku(self, sku: str) -> Product | None:
        """Fetch a product by unique SKU."""
        stmt = select(Product).where(Product.sku == sku.strip().upper())
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_variant_by_sku(self, sku: str) -> ProductVariant | None:
        """Fetch a product variant by unique SKU."""
        stmt = select(ProductVariant).where(ProductVariant.sku == sku.strip().upper())
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_products(
        self,
        filters: ProductFilter,
        *,
        active_only: bool,
        allow_sku_search: bool,
    ) -> tuple[list[Product], int]:
        """Search, filter, sort, and paginate products without loading full tables."""
        conditions = []

        if active_only:
            conditions.append(Product.status == ProductStatus.ACTIVE)
            conditions.append(Product.is_active.is_(True))
        elif filters.status is not None:
            conditions.append(Product.status == filters.status)

        if filters.search:
            term = f"%{filters.search.strip()}%"
            search_clauses = [
                Product.name.ilike(term),
                Product.short_description.ilike(term),
            ]
            if allow_sku_search:
                search_clauses.append(Product.sku.ilike(term))
            conditions.append(or_(*search_clauses))

        if filters.category_id is not None:
            cat_subquery = select(ProductCategory.product_id).where(
                ProductCategory.category_id == filters.category_id
            )
            conditions.append(Product.id.in_(cat_subquery))

        if filters.brand:
            conditions.append(Product.brand.ilike(filters.brand.strip()))

        if filters.min_price is not None:
            conditions.append(Product.base_price >= filters.min_price)

        if filters.max_price is not None:
            conditions.append(Product.base_price <= filters.max_price)

        if filters.is_featured is not None:
            conditions.append(Product.is_featured.is_(filters.is_featured))

        count_stmt = select(func.count()).select_from(Product).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        sort_column_map = {
            "created_at": Product.created_at,
            "updated_at": Product.updated_at,
            "base_price": Product.base_price,
            "name": Product.name,
        }
        sort_col = sort_column_map[filters.sort_by]
        order_expr = asc(sort_col) if filters.sort_order == "asc" else desc(sort_col)

        offset = (filters.page - 1) * filters.page_size
        list_stmt = (
            select(Product)
            .where(*conditions)
            .options(*self._base_load_options())
            .order_by(order_expr, Product.id.asc())
            .offset(offset)
            .limit(filters.page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def create(
        self,
        *,
        name: str,
        slug: str,
        description: str | None,
        short_description: str | None,
        sku: str,
        brand: str | None,
        base_price: Decimal,
        sale_price: Decimal | None,
        currency: str,
        status: str,
        is_featured: bool,
        is_active: bool,
        metadata: dict[str, Any],
        created_by: uuid.UUID | None,
    ) -> Product:
        """Persist a new product record and flush to obtain its ID."""
        product = Product(
            name=name.strip(),
            slug=slug,
            description=description,
            short_description=short_description,
            sku=sku,
            brand=brand.strip() if brand else None,
            base_price=base_price,
            sale_price=sale_price,
            currency=currency,
            status=status,
            is_featured=is_featured,
            is_active=is_active,
            metadata_json=metadata,
            created_by=created_by,
            updated_by=created_by,
        )
        self._session.add(product)
        await self._session.flush()
        return product

    async def sync_categories(
        self,
        product_id: uuid.UUID,
        category_ids: list[uuid.UUID],
    ) -> None:
        """Replace product-category associations idempotently."""
        await self._session.execute(
            delete(ProductCategory).where(ProductCategory.product_id == product_id)
        )
        unique_ids = list(dict.fromkeys(category_ids))
        for cat_id in unique_ids:
            self._session.add(ProductCategory(product_id=product_id, category_id=cat_id))
        await self._session.flush()

    async def save(self, product: Product) -> Product:
        """Flush changes and refresh product timestamps."""
        await self._session.flush()
        await self._session.refresh(product)
        return product

    async def list_images(self, product_id: uuid.UUID) -> list[ProductImage]:
        """List images for a product ordered by display_order."""
        stmt = (
            select(ProductImage)
            .where(ProductImage.product_id == product_id)
            .order_by(ProductImage.display_order.asc(), ProductImage.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_image(
        self,
        product_id: uuid.UUID,
        image_id: uuid.UUID,
    ) -> ProductImage | None:
        """Fetch a specific image belonging to a product."""
        stmt = select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def clear_primary_image(self, product_id: uuid.UUID) -> None:
        """Unset is_primary on any existing primary image for a product."""
        stmt = (
            update(ProductImage)
            .where(
                ProductImage.product_id == product_id,
                ProductImage.is_primary.is_(True),
            )
            .values(is_primary=False)
        )
        await self._session.execute(stmt)

    async def add_image(
        self,
        *,
        product_id: uuid.UUID,
        image_url: str,
        alt_text: str | None,
        display_order: int,
        is_primary: bool,
    ) -> ProductImage:
        """Attach a new image metadata record to a product."""
        image = ProductImage(
            product_id=product_id,
            image_url=image_url,
            alt_text=alt_text,
            display_order=display_order,
            is_primary=is_primary,
        )
        self._session.add(image)
        await self._session.flush()
        await self._session.refresh(image)
        return image

    async def delete_image(self, image: ProductImage) -> None:
        """Delete a product image metadata record."""
        await self._session.delete(image)
        await self._session.flush()

    async def list_variants(self, product_id: uuid.UUID) -> list[ProductVariant]:
        """List variants belonging to a product."""
        stmt = (
            select(ProductVariant)
            .where(ProductVariant.product_id == product_id)
            .order_by(ProductVariant.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_variant(
        self,
        *,
        product_id: uuid.UUID,
        sku: str,
        name: str,
        attributes: dict[str, Any],
        price_override: Decimal | None,
        is_active: bool,
    ) -> ProductVariant:
        """Create a new product variant."""
        variant = ProductVariant(
            product_id=product_id,
            sku=sku,
            name=name.strip(),
            attributes=attributes,
            price_override=price_override,
            is_active=is_active,
        )
        self._session.add(variant)
        await self._session.flush()
        await self._session.refresh(variant)
        return variant
