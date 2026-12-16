"""Versioned HTTP endpoints for product catalog, images, and variants."""

import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import get_optional_current_user, require_roles
from app.modules.products.models import ProductStatus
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
from app.modules.products.service import ProductService
from app.modules.users.constants import RoleName
from app.modules.users.models import User

router = APIRouter(prefix="/products", tags=["products"])


def get_product_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProductService:
    """Provide ProductService bound to the current request session."""
    return ProductService(session)


def _is_admin(user: User | None) -> bool:
    return user is not None and RoleName.ADMIN in user.role_names


def _is_staff(user: User | None) -> bool:
    if user is None:
        return False
    roles = set(user.role_names)
    return RoleName.ADMIN in roles or RoleName.SUPPORT_AGENT in roles


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        409: {"description": "Duplicate SKU or slug"},
    },
)
async def create_product(
    payload: ProductCreate,
    admin_user: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ProductResponse:
    """Create a new catalog product with Decimal pricing and category links."""
    return await service.create_product(payload, actor_id=admin_user.id)


@router.get(
    "",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
    summary="List and search products",
)
async def list_products(
    service: Annotated[ProductService, Depends(get_product_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=200)] = None,
    category_id: uuid.UUID | None = None,
    brand: Annotated[str | None, Query(max_length=120)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    product_status: Annotated[ProductStatus | None, Query(alias="status")] = None,
    is_featured: bool | None = None,
    sort_by: Literal["created_at", "base_price", "name", "updated_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
) -> ProductListResponse:
    """List paginated products (non-admins see active products only)."""
    filters = ProductFilter(
        page=page,
        page_size=page_size,
        search=search,
        category_id=category_id,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        status=product_status,
        is_featured=is_featured,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return await service.list_products(
        filters,
        active_only=not _is_admin(current_user),
        allow_sku_search=_is_staff(current_user),
    )


@router.get(
    "/slug/{slug}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Get product by slug",
    responses={404: {"description": "Product not found"}},
)
async def get_product_by_slug(
    slug: str,
    service: Annotated[ProductService, Depends(get_product_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> ProductResponse:
    """Retrieve a product by unique URL slug."""
    return await service.get_product_by_slug(slug, active_only=not _is_admin(current_user))


@router.get(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Get product details by ID",
    responses={404: {"description": "Product not found"}},
)
async def get_product(
    product_id: uuid.UUID,
    service: Annotated[ProductService, Depends(get_product_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> ProductResponse:
    """Retrieve a single product by UUID."""
    return await service.get_product(product_id, active_only=not _is_admin(current_user))


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a product (Admin only)",
    responses={
        400: {"description": "Invalid pricing"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not found"},
        409: {"description": "Conflict"},
    },
)
async def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    admin_user: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ProductResponse:
    """Partially update a product."""
    return await service.update_product(product_id, payload, actor_id=admin_user.id)


@router.delete(
    "/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive a product safely (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not found"},
    },
)
async def archive_product(
    product_id: uuid.UUID,
    admin_user: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ProductResponse:
    """Soft-archive a product (status='archived', is_active=False)."""
    return await service.archive_product(product_id, actor_id=admin_user.id)


@router.get(
    "/{product_id}/images",
    response_model=list[ProductImageResponse],
    status_code=status.HTTP_200_OK,
    summary="List product images",
    responses={404: {"description": "Product not found"}},
)
async def list_product_images(
    product_id: uuid.UUID,
    service: Annotated[ProductService, Depends(get_product_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> list[ProductImageResponse]:
    """List image metadata attached to a product."""
    return await service.list_images(product_id, active_only=not _is_admin(current_user))


@router.post(
    "/{product_id}/images",
    response_model=ProductImageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add product image metadata (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Product not found"},
    },
)
async def add_product_image(
    product_id: uuid.UUID,
    payload: ProductImageCreate,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ProductImageResponse:
    """Attach image URL metadata to a product."""
    return await service.add_image(product_id, payload)


@router.delete(
    "/{product_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove product image metadata (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Image not found"},
    },
)
async def delete_product_image(
    product_id: uuid.UUID,
    image_id: uuid.UUID,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> None:
    """Remove product image metadata."""
    await service.delete_image(product_id, image_id)


@router.post(
    "/{product_id}/variants",
    response_model=ProductVariantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a product variant (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Product not found"},
        409: {"description": "Duplicate variant SKU"},
    },
)
async def add_product_variant(
    product_id: uuid.UUID,
    payload: ProductVariantCreate,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[ProductService, Depends(get_product_service)],
) -> ProductVariantResponse:
    """Create a variant for an existing product."""
    return await service.add_variant(product_id, payload)
