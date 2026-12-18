"""Pydantic v2 schemas for saved customer addresses."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AddressCreateRequest(BaseModel):
    """Payload to create a saved customer address."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(default="Home", min_length=1, max_length=64)
    full_name: str = Field(min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, max_length=32)
    line1: str = Field(min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    postal_code: str = Field(min_length=3, max_length=32)
    country: str = Field(default="US", min_length=2, max_length=2)
    is_default_shipping: bool = False
    is_default_billing: bool = False


class AddressUpdateRequest(BaseModel):
    """Payload to partially update a saved customer address."""

    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=64)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, max_length=32)
    line1: str | None = Field(default=None, min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=120)
    state: str | None = Field(default=None, min_length=2, max_length=120)
    postal_code: str | None = Field(default=None, min_length=3, max_length=32)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    is_default_shipping: bool | None = None
    is_default_billing: bool | None = None


class AddressResponse(BaseModel):
    """Serialized saved customer address."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    label: str
    full_name: str
    phone_number: str | None
    line1: str
    line2: str | None
    city: str
    state: str
    postal_code: str
    country: str
    is_default_shipping: bool
    is_default_billing: bool
    created_at: datetime
    updated_at: datetime


class AddressListResponse(BaseModel):
    """List of saved customer addresses."""

    items: list[AddressResponse]
    total: int
