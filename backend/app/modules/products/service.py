"""Business logic service for product catalog, images, variants, and search."""

import math
import uuid
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.slugs import slugify
from app.modules.categories.repository import CategoryRepository
from app.modules.products.models import Product, ProductStatus
from app.modules.products.repository import ProductRepository
from app.modules.products.schemas import (
    ProductCreate,
    ProductFilter,
    ProductImageCreate,
    ProductImageResponse,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
    ProductVariantCreate,
    ProductVariantResponse,
)
from app.modules.products.storage import ExternalURLMediaStorage, MediaStoragePort


def _to_product_response(
    product: Product,
    *,
    average_rating: Decimal = Decimal("0.00"),
    review_count: int = 0,
) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        description=product.description,
        short_description=product.short_description,
        sku=product.sku,
        brand=product.brand,
        base_price=product.base_price,
        sale_price=product.sale_price,
        currency=product.currency,
        status=product.status,
        is_featured=product.is_featured,
        is_active=product.is_active,
        metadata=product.metadata_json,
        category_ids=[link.category_id for link in product.category_links],
        images=[ProductImageResponse.model_validate(img) for img in product.images],
        variants=[ProductVariantResponse.model_validate(var) for var in product.variants],
        average_rating=average_rating,
        review_count=review_count,
        created_at=product.created_at,
        updated_at=product.updated_at,
        created_by=product.created_by,
        updated_by=product.updated_by,
    )


class ProductService:
    """Orchestrates product lifecycle, validation, associations, and search."""

    def __init__(
        self,
        session: AsyncSession,
        media_storage: MediaStoragePort | None = None,
    ) -> None:
        self._session = session
        self._repo = ProductRepository(session)
        self._categories = CategoryRepository(session)
        self._storage: MediaStoragePort = media_storage or ExternalURLMediaStorage()

    async def create_product(
        self,
        payload: ProductCreate,
        *,
        actor_id: uuid.UUID,
    ) -> ProductResponse:
        """Create a new product with validated SKU, slug, pricing, and categories."""
        resolved_slug = payload.slug or slugify(payload.name, max_length=220)

        if await self._repo.get_by_sku(payload.sku) is not None:
            raise ConflictError(f"Product SKU '{payload.sku}' already exists.")
        if await self._repo.get_by_slug(resolved_slug) is not None:
            raise ConflictError(f"Product slug '{resolved_slug}' already exists.")

        await self._ensure_categories_exist(payload.category_ids)

        try:
            product = await self._repo.create(
                name=payload.name,
                slug=resolved_slug,
                description=payload.description,
                short_description=payload.short_description,
                sku=payload.sku,
                brand=payload.brand,
                base_price=payload.base_price,
                sale_price=payload.sale_price,
                currency=payload.currency,
                status=payload.status,
                is_featured=payload.is_featured,
                is_active=payload.is_active,
                metadata=payload.metadata,
                created_by=actor_id,
            )
            if payload.category_ids:
                await self._repo.sync_categories(product.id, payload.category_ids)
        except IntegrityError as exc:
            raise ConflictError("Product violates uniqueness or constraint rules.") from exc

        hydrated = await self._repo.get_by_id(product.id)
        if hydrated is None:
            raise NotFoundError("Newly created product could not be loaded.")
        return _to_product_response(hydrated)

    async def list_products(
        self,
        filters: ProductFilter,
        *,
        active_only: bool,
        allow_sku_search: bool,
    ) -> ProductListResponse:
        """Return paginated, filtered, and sorted products."""
        if (
            filters.min_price is not None
            and filters.max_price is not None
            and filters.min_price > filters.max_price
        ):
            raise BadRequestError("min_price cannot exceed max_price.")

        items, total = await self._repo.list_products(
            filters,
            active_only=active_only,
            allow_sku_search=allow_sku_search,
        )
        from app.modules.reviews.aggregation import RatingAggregationService

        briefs = await RatingAggregationService(self._session).get_bulk_product_briefs(
            [item.id for item in items]
        )
        total_pages = math.ceil(total / filters.page_size) if total > 0 else 0
        return ProductListResponse(
            items=[
                _to_product_response(
                    item,
                    average_rating=(
                        briefs[item.id].average_rating
                        if item.id in briefs
                        else Decimal("0.00")
                    ),
                    review_count=briefs[item.id].total_reviews if item.id in briefs else 0,
                )
                for item in items
            ],
            total=total,
            page=filters.page,
            page_size=filters.page_size,
            total_pages=total_pages,
        )

    async def get_product(
        self,
        product_id: uuid.UUID,
        *,
        active_only: bool,
    ) -> ProductResponse:
        """Retrieve a product by UUID enforcing active visibility for non-admins."""
        product = await self._repo.get_by_id(product_id)
        if product is None or (
            active_only and (product.status != ProductStatus.ACTIVE or not product.is_active)
        ):
            raise NotFoundError("Product not found.")
        from app.modules.reviews.aggregation import RatingAggregationService

        briefs = await RatingAggregationService(self._session).get_bulk_product_briefs(
            [product.id]
        )
        brief = briefs.get(product.id)
        return _to_product_response(
            product,
            average_rating=brief.average_rating if brief is not None else Decimal("0.00"),
            review_count=brief.total_reviews if brief is not None else 0,
        )

    async def get_product_by_slug(
        self,
        slug: str,
        *,
        active_only: bool,
    ) -> ProductResponse:
        """Retrieve a product by slug enforcing active visibility for non-admins."""
        product = await self._repo.get_by_slug(slug)
        if product is None or (
            active_only and (product.status != ProductStatus.ACTIVE or not product.is_active)
        ):
            raise NotFoundError("Product not found.")
        from app.modules.reviews.aggregation import RatingAggregationService

        briefs = await RatingAggregationService(self._session).get_bulk_product_briefs(
            [product.id]
        )
        brief = briefs.get(product.id)
        return _to_product_response(
            product,
            average_rating=brief.average_rating if brief is not None else Decimal("0.00"),
            review_count=brief.total_reviews if brief is not None else 0,
        )

    async def update_product(
        self,
        product_id: uuid.UUID,
        payload: ProductUpdate,
        *,
        actor_id: uuid.UUID,
    ) -> ProductResponse:
        """Partially update a product with price, SKU, slug, and category validation."""
        product = await self._repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError("Product not found.")

        fields_set = payload.model_fields_set

        if "sku" in fields_set and payload.sku is not None and payload.sku != product.sku:
            existing_sku = await self._repo.get_by_sku(payload.sku)
            if existing_sku is not None and existing_sku.id != product.id:
                raise ConflictError(f"Product SKU '{payload.sku}' already exists.")
            product.sku = payload.sku

        if "slug" in fields_set and payload.slug is not None and payload.slug != product.slug:
            existing_slug = await self._repo.get_by_slug(payload.slug)
            if existing_slug is not None and existing_slug.id != product.id:
                raise ConflictError(f"Product slug '{payload.slug}' already exists.")
            product.slug = payload.slug

        effective_base = (
            payload.base_price
            if "base_price" in fields_set and payload.base_price is not None
            else product.base_price
        )
        effective_sale = (
            payload.sale_price if "sale_price" in fields_set else product.sale_price
        )
        if effective_sale is not None and effective_sale > effective_base:
            raise BadRequestError("sale_price cannot exceed base_price.")

        if "category_ids" in fields_set and payload.category_ids is not None:
            await self._ensure_categories_exist(payload.category_ids)
            await self._repo.sync_categories(product.id, payload.category_ids)

        if "name" in fields_set and payload.name is not None:
            product.name = payload.name.strip()
        if "description" in fields_set:
            product.description = payload.description
        if "short_description" in fields_set:
            product.short_description = payload.short_description
        if "brand" in fields_set:
            product.brand = payload.brand.strip() if payload.brand else None
        if "base_price" in fields_set and payload.base_price is not None:
            product.base_price = payload.base_price
        if "sale_price" in fields_set:
            product.sale_price = payload.sale_price
        if "currency" in fields_set and payload.currency is not None:
            product.currency = payload.currency
        if "status" in fields_set and payload.status is not None:
            product.status = payload.status
        if "is_featured" in fields_set and payload.is_featured is not None:
            product.is_featured = payload.is_featured
        if "is_active" in fields_set and payload.is_active is not None:
            product.is_active = payload.is_active
        if "metadata" in fields_set and payload.metadata is not None:
            product.metadata_json = payload.metadata

        product.updated_by = actor_id

        try:
            await self._repo.save(product)
        except IntegrityError as exc:
            raise ConflictError("Product update violates database constraints.") from exc

        hydrated = await self._repo.get_by_id(product.id)
        if hydrated is None:
            raise NotFoundError("Product not found after update.")
        return _to_product_response(hydrated)

    async def archive_product(
        self,
        product_id: uuid.UUID,
        *,
        actor_id: uuid.UUID,
    ) -> ProductResponse:
        """Soft-archive a product instead of hard deletion."""
        product = await self._repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError("Product not found.")

        product.status = ProductStatus.ARCHIVED
        product.is_active = False
        product.updated_by = actor_id
        await self._repo.save(product)

        hydrated = await self._repo.get_by_id(product.id)
        if hydrated is None:
            raise NotFoundError("Product not found after archival.")
        return _to_product_response(hydrated)

    async def list_images(
        self,
        product_id: uuid.UUID,
        *,
        active_only: bool,
    ) -> list[ProductImageResponse]:
        """List image metadata for a product."""
        await self.get_product(product_id, active_only=active_only)
        images = await self._repo.list_images(product_id)
        return [ProductImageResponse.model_validate(img) for img in images]

    async def add_image(
        self,
        product_id: uuid.UUID,
        payload: ProductImageCreate,
    ) -> ProductImageResponse:
        """Attach image metadata to a product, enforcing single primary image."""
        product = await self._repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError("Product not found.")

        resolved_url = self._storage.resolve_public_url(payload.image_url)
        if payload.is_primary:
            await self._repo.clear_primary_image(product_id)

        try:
            image = await self._repo.add_image(
                product_id=product_id,
                image_url=resolved_url,
                alt_text=payload.alt_text,
                display_order=payload.display_order,
                is_primary=payload.is_primary,
            )
        except IntegrityError as exc:
            raise ConflictError("Product image violates uniqueness constraints.") from exc

        return ProductImageResponse.model_validate(image)

    async def delete_image(
        self,
        product_id: uuid.UUID,
        image_id: uuid.UUID,
    ) -> None:
        """Remove product image metadata."""
        image = await self._repo.get_image(product_id, image_id)
        if image is None:
            raise NotFoundError("Product image not found.")
        await self._repo.delete_image(image)

    async def add_variant(
        self,
        product_id: uuid.UUID,
        payload: ProductVariantCreate,
    ) -> ProductVariantResponse:
        """Create a variant for an existing product."""
        product = await self._repo.get_by_id(product_id)
        if product is None:
            raise NotFoundError("Product not found.")

        if await self._repo.get_variant_by_sku(payload.sku) is not None:
            raise ConflictError(f"Variant SKU '{payload.sku}' already exists.")

        try:
            variant = await self._repo.add_variant(
                product_id=product_id,
                sku=payload.sku,
                name=payload.name,
                attributes=payload.attributes,
                price_override=payload.price_override,
                is_active=payload.is_active,
            )
        except IntegrityError as exc:
            raise ConflictError("Variant violates database constraints.") from exc

        return ProductVariantResponse.model_validate(variant)

    async def _ensure_categories_exist(self, category_ids: list[uuid.UUID]) -> None:
        if not category_ids:
            return
        unique_ids = list(dict.fromkeys(category_ids))
        found_ids = await self._categories.get_existing_ids(unique_ids)
        missing = [str(cid) for cid in unique_ids if cid not in found_ids]
        if missing:
            raise NotFoundError(f"Categories not found: {', '.join(missing)}")
