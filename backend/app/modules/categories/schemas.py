"""Pydantic v2 schemas for category management and hierarchical trees."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.slugs import slugify


class CategoryCreate(BaseModel):
    """Payload for creating a new product category."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120, examples=["Electronics"])
    slug: str | None = Field(default=None, min_length=1, max_length=140, examples=["electronics"])
    description: str | None = Field(default=None, max_length=2000)
    parent_id: uuid.UUID | None = None
    image_url: str | None = Field(default=None, max_length=500)
    is_active: bool = True
    display_order: int = Field(default=0, ge=0)

    @field_validator("slug")
    @classmethod
    def _normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return slugify(value, max_length=140)

    @field_validator("image_url")
    @classmethod
    def _validate_image_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("image_url must start with 'http://' or 'https://'.")
        return cleaned


class CategoryUpdate(BaseModel):
    """Partial update payload for an existing category."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    parent_id: uuid.UUID | None = None
    image_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    display_order: int | None = Field(default=None, ge=0)

    @field_validator("slug")
    @classmethod
    def _normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return slugify(value, max_length=140)

    @field_validator("image_url")
    @classmethod
    def _validate_image_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("image_url must start with 'http://' or 'https://'.")
        return cleaned


class CategoryResponse(BaseModel):
    """Public representation of a category."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    parent_id: uuid.UUID | None
    image_url: str | None
    is_active: bool
    display_order: int
    created_at: datetime
    updated_at: datetime


class CategoryTreeNode(CategoryResponse):
    """Recursive category node with nested child categories."""

    children: list["CategoryTreeNode"] = Field(default_factory=list)


class CategoryDeleteResponse(BaseModel):
    """Result of safe category deletion or deactivation."""

    id: uuid.UUID
    action: Literal["deleted", "deactivated"]
    message: str
