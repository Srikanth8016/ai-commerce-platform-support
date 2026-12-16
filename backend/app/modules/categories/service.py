"""Business logic service for category management and hierarchy validation."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.slugs import slugify
from app.modules.categories.models import Category
from app.modules.categories.repository import CategoryRepository
from app.modules.categories.schemas import (
    CategoryCreate,
    CategoryDeleteResponse,
    CategoryResponse,
    CategoryTreeNode,
    CategoryUpdate,
)


class CategoryService:
    """Orchestrates category CRUD, tree building, and cycle prevention."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = CategoryRepository(session)

    async def create_category(self, payload: CategoryCreate) -> CategoryResponse:
        """Create a new category with validated slug and parent reference."""
        resolved_slug = payload.slug or slugify(payload.name, max_length=140)

        if await self._repo.get_by_slug(resolved_slug) is not None:
            raise ConflictError(f"Category slug '{resolved_slug}' already exists.")

        if payload.parent_id is not None:
            parent = await self._repo.get_by_id(payload.parent_id)
            if parent is None:
                raise NotFoundError("Parent category not found.")

        try:
            category = await self._repo.create(
                name=payload.name,
                slug=resolved_slug,
                description=payload.description,
                parent_id=payload.parent_id,
                image_url=payload.image_url,
                is_active=payload.is_active,
                display_order=payload.display_order,
            )
        except IntegrityError as exc:
            raise ConflictError("Category violates uniqueness or hierarchy constraints.") from exc

        return CategoryResponse.model_validate(category)

    async def list_categories(self, *, active_only: bool = True) -> list[CategoryResponse]:
        """Return flat list of categories."""
        items = await self._repo.list_categories(active_only=active_only)
        return [CategoryResponse.model_validate(item) for item in items]

    async def get_category_tree(self, *, active_only: bool = True) -> list[CategoryTreeNode]:
        """Return nested category tree assembled in O(n) from a single query."""
        items = await self._repo.list_categories(active_only=active_only)
        nodes: dict[uuid.UUID, CategoryTreeNode] = {
            item.id: CategoryTreeNode(**CategoryResponse.model_validate(item).model_dump())
            for item in items
        }

        roots: list[CategoryTreeNode] = []
        for item in items:
            node = nodes[item.id]
            if item.parent_id is not None and item.parent_id in nodes:
                nodes[item.parent_id].children.append(node)
            else:
                roots.append(node)
        return roots

    async def get_category(
        self,
        category_id: uuid.UUID,
        *,
        active_only: bool = True,
    ) -> CategoryResponse:
        """Fetch a single category by ID."""
        category = await self._repo.get_by_id(category_id)
        if category is None or (active_only and not category.is_active):
            raise NotFoundError("Category not found.")
        return CategoryResponse.model_validate(category)

    async def update_category(
        self,
        category_id: uuid.UUID,
        payload: CategoryUpdate,
    ) -> CategoryResponse:
        """Update category fields while preventing circular hierarchies."""
        category = await self._repo.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.")

        fields_set = payload.model_fields_set

        if "slug" in fields_set and payload.slug is not None and payload.slug != category.slug:
            existing_slug = await self._repo.get_by_slug(payload.slug)
            if existing_slug is not None and existing_slug.id != category.id:
                raise ConflictError(f"Category slug '{payload.slug}' already exists.")
            category.slug = payload.slug

        if "parent_id" in fields_set:
            await self._validate_parent_assignment(
                category_id=category.id,
                new_parent_id=payload.parent_id,
            )
            category.parent_id = payload.parent_id

        if "name" in fields_set and payload.name is not None:
            category.name = payload.name.strip()
        if "description" in fields_set:
            category.description = payload.description
        if "image_url" in fields_set:
            category.image_url = payload.image_url
        if "is_active" in fields_set and payload.is_active is not None:
            category.is_active = payload.is_active
        if "display_order" in fields_set and payload.display_order is not None:
            category.display_order = payload.display_order

        try:
            saved = await self._repo.save(category)
        except IntegrityError as exc:
            raise ConflictError("Category update violates database constraints.") from exc

        return CategoryResponse.model_validate(saved)

    async def delete_or_deactivate_category(
        self,
        category_id: uuid.UUID,
    ) -> CategoryDeleteResponse:
        """Deactivate a category if it has products or children; otherwise delete it."""
        category = await self._repo.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found.")

        has_links = await self._repo.has_products(category.id)
        has_children = await self._repo.has_children(category.id)

        if has_links or has_children:
            category.is_active = False
            await self._repo.save(category)
            return CategoryDeleteResponse(
                id=category.id,
                action="deactivated",
                message="Category has associated products or subcategories and was deactivated.",
            )

        await self._repo.delete(category)
        return CategoryDeleteResponse(
            id=category_id,
            action="deleted",
            message="Category deleted permanently.",
        )

    async def _validate_parent_assignment(
        self,
        *,
        category_id: uuid.UUID,
        new_parent_id: uuid.UUID | None,
    ) -> None:
        if new_parent_id is None:
            return
        if new_parent_id == category_id:
            raise BadRequestError("A category cannot be its own parent.")

        visited: set[uuid.UUID] = {category_id}
        cursor_id: uuid.UUID | None = new_parent_id
        while cursor_id is not None:
            if cursor_id in visited:
                raise BadRequestError("Circular category hierarchy is not allowed.")
            visited.add(cursor_id)
            parent: Category | None = await self._repo.get_by_id(cursor_id)
            if parent is None:
                raise NotFoundError("Parent category not found.")
            cursor_id = parent.parent_id
