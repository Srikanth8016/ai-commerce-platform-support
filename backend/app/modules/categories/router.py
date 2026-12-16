"""Versioned HTTP endpoints for category management and hierarchical browsing."""

import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import get_optional_current_user, require_roles
from app.modules.categories.schemas import (
    CategoryCreate,
    CategoryDeleteResponse,
    CategoryResponse,
    CategoryTreeNode,
    CategoryUpdate,
)
from app.modules.categories.service import CategoryService
from app.modules.products.models import ProductStatus
from app.modules.products.schemas import ProductFilter, ProductListResponse
from app.modules.products.service import ProductService
from app.modules.users.constants import RoleName
from app.modules.users.models import User

router = APIRouter(prefix="/categories", tags=["categories"])


def get_category_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CategoryService:
    """Provide CategoryService bound to the current request session."""
    return CategoryService(session)


def get_product_service_for_category(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProductService:
    """Provide ProductService for listing products in a category."""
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
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        409: {"description": "Duplicate slug"},
    },
)
async def create_category(
    payload: CategoryCreate,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryResponse:
    """Create a new product category."""
    return await service.create_category(payload)


@router.get(
    "",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List categories",
)
async def list_categories(
    service: Annotated[CategoryService, Depends(get_category_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    include_inactive: Annotated[
        bool,
        Query(description="Admin-only: include inactive categories"),
    ] = False,
) -> list[CategoryResponse]:
    """List categories (restricted to active categories for non-admin users)."""
    active_only = not (_is_admin(current_user) and include_inactive)
    return await service.list_categories(active_only=active_only)


@router.get(
    "/tree",
    response_model=list[CategoryTreeNode],
    status_code=status.HTTP_200_OK,
    summary="Get hierarchical category tree",
)
async def get_category_tree(
    service: Annotated[CategoryService, Depends(get_category_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    include_inactive: Annotated[
        bool,
        Query(description="Admin-only: include inactive categories"),
    ] = False,
) -> list[CategoryTreeNode]:
    """Return nested categories assembled efficiently."""
    active_only = not (_is_admin(current_user) and include_inactive)
    return await service.get_category_tree(active_only=active_only)


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get category details",
    responses={404: {"description": "Category not found"}},
)
async def get_category(
    category_id: uuid.UUID,
    service: Annotated[CategoryService, Depends(get_category_service)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CategoryResponse:
    """Fetch a single category by UUID."""
    return await service.get_category(category_id, active_only=not _is_admin(current_user))


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a category (Admin only)",
    responses={
        400: {"description": "Circular hierarchy"},
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not found"},
    },
)
async def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryResponse:
    """Update a category while preventing self-parenting and circular hierarchies."""
    return await service.update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    response_model=CategoryDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Safely delete or deactivate a category (Admin only)",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Not found"},
    },
)
async def delete_category(
    category_id: uuid.UUID,
    _: Annotated[User, Depends(require_roles(RoleName.ADMIN))],
    service: Annotated[CategoryService, Depends(get_category_service)],
) -> CategoryDeleteResponse:
    """Deactivate a category if it has products/children, or delete it permanently."""
    return await service.delete_or_deactivate_category(category_id)


@router.get(
    "/{category_id}/products",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
    summary="List products belonging to a category",
    responses={404: {"description": "Category not found"}},
)
async def list_category_products(
    category_id: uuid.UUID,
    category_service: Annotated[CategoryService, Depends(get_category_service)],
    product_service: Annotated[ProductService, Depends(get_product_service_for_category)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=200)] = None,
    brand: Annotated[str | None, Query(max_length=120)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    product_status: Annotated[ProductStatus | None, Query(alias="status")] = None,
    is_featured: bool | None = None,
    sort_by: Literal["created_at", "base_price", "name", "updated_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
) -> ProductListResponse:
    """List paginated products in a specific category."""
    is_admin = _is_admin(current_user)
    await category_service.get_category(category_id, active_only=not is_admin)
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
    return await product_service.list_products(
        filters,
        active_only=not is_admin,
        allow_sku_search=_is_staff(current_user),
    )
