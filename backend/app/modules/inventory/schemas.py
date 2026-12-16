"""Pydantic v2 schemas for inventory management, stock operations, and reporting."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InventoryCreate(BaseModel):
    """Payload for creating a warehouse inventory record."""

    model_config = ConfigDict(extra="forbid")

    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    warehouse_code: str = Field(default="DEFAULT", min_length=1, max_length=64)
    on_hand_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=10, ge=0)

    @field_validator("warehouse_code")
    @classmethod
    def _normalize_warehouse(cls, value: str) -> str:
        return value.strip().upper()


class InventoryUpdate(BaseModel):
    """Partial update payload for non-ledger inventory settings."""

    model_config = ConfigDict(extra="forbid")

    reorder_level: int | None = Field(default=None, ge=0)


class InventoryResponse(BaseModel):
    """Public inventory stock representation including computed available_quantity."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID | None
    warehouse_code: str
    on_hand_quantity: int
    reserved_quantity: int
    available_quantity: int
    reorder_level: int
    created_at: datetime
    updated_at: datetime


class InventoryListResponse(BaseModel):
    """Paginated list of inventory records."""

    items: list[InventoryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class StockReceiveRequest(BaseModel):
    """Payload for receiving physical stock into a warehouse."""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(gt=0, examples=[50])
    reference_type: str | None = Field(default="purchase_order", max_length=64)
    reference_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=128)
    reason: str | None = Field(default="Supplier stock receipt", max_length=255)
    notes: str | None = Field(default=None, max_length=2000)


class StockAdjustmentRequest(BaseModel):
    """Payload for positive or negative authorized stock corrections."""

    model_config = ConfigDict(extra="forbid")

    adjustment: int = Field(description="Non-zero positive or negative quantity delta")
    reason: str = Field(min_length=3, max_length=255, examples=["Cycle count correction"])
    notes: str | None = Field(default=None, max_length=2000)
    reference_type: str | None = Field(default="manual_adjustment", max_length=64)
    reference_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("adjustment")
    @classmethod
    def _non_zero_adjustment(cls, value: int) -> int:
        if value == 0:
            raise ValueError("adjustment must be non-zero.")
        return value


class StockReservationRequest(BaseModel):
    """Payload for reserving available stock for a pending checkout or order."""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(gt=0, examples=[2])
    reservation_reference: str = Field(min_length=1, max_length=128, examples=["chk-1001"])
    order_id: uuid.UUID | None = None
    ttl_minutes: int = Field(default=15, ge=1, le=10080)
    notes: str | None = Field(default=None, max_length=2000)


class StockReservationResponse(BaseModel):
    """Public representation of an inventory reservation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inventory_id: uuid.UUID
    order_id: uuid.UUID | None
    reservation_reference: str
    quantity: int
    status: str
    expires_at: datetime
    created_at: datetime
    updated_at: datetime


class ReservationListResponse(BaseModel):
    """Paginated list of inventory reservations."""

    items: list[StockReservationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class StockReleaseRequest(BaseModel):
    """Payload for releasing an active stock reservation."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default="Checkout cancelled", max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    mark_cancelled: bool = False


class StockConfirmationRequest(BaseModel):
    """Payload for confirming a reservation and deducting physical stock."""

    model_config = ConfigDict(extra="forbid")

    order_id: uuid.UUID | None = None
    reason: str | None = Field(default="Order confirmed", max_length=255)
    notes: str | None = Field(default=None, max_length=2000)


class StockReturnRequest(BaseModel):
    """Payload for processing a customer or warehouse stock return."""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(gt=0, examples=[1])
    is_restockable: bool = Field(
        default=True,
        description="Only sellable returns increment on_hand_quantity.",
    )
    reference_type: str | None = Field(default="return", max_length=64)
    reference_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=128)
    reason: str = Field(min_length=3, max_length=255, examples=["Customer return - unopened"])
    notes: str | None = Field(default=None, max_length=2000)


class InventoryTransactionResponse(BaseModel):
    """Public representation of an immutable inventory transaction."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inventory_id: uuid.UUID
    transaction_type: str
    quantity: int
    reference_type: str | None
    reference_id: str | None
    idempotency_key: str | None
    reason: str | None
    notes: str | None
    performed_by: uuid.UUID | None
    created_at: datetime


class InventoryTransactionListResponse(BaseModel):
    """Paginated list of inventory transactions."""

    items: list[InventoryTransactionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class LowStockResponse(BaseModel):
    """Paginated low-stock or out-of-stock alert report."""

    items: list[InventoryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    alert_type: Literal["low_stock", "out_of_stock"]


class InventorySummaryResponse(BaseModel):
    """Aggregated warehouse inventory health metrics."""

    total_records: int
    total_on_hand: int
    total_reserved: int
    total_available: int
    low_stock_count: int
    out_of_stock_count: int
