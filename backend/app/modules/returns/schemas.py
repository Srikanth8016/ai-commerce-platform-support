"""Pydantic v2 schemas for return policies, return requests, inspections, and history."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.returns.models import ReturnItemCondition, ReturnReason, ReturnStatus


class ReturnItemCreateInput(BaseModel):
    """Order item and quantity requested for return."""

    order_item_id: uuid.UUID
    quantity: int = Field(gt=0, le=10000)


class ReturnRequestCreate(BaseModel):
    """Customer request to initiate a full or partial return."""

    order_id: uuid.UUID
    return_reason: ReturnReason
    customer_description: str | None = Field(default=None, max_length=2000)
    items: list[ReturnItemCreateInput] = Field(min_length=1)


class ReturnCancelRequest(BaseModel):
    """Customer request to cancel an eligible return request."""

    reason: str | None = Field(default=None, max_length=255)


class ReturnItemApprovalInput(BaseModel):
    """Optional per-item approved quantity override during admin approval."""

    order_item_id: uuid.UUID
    quantity_approved: int = Field(ge=0, le=10000)


class ReturnApproveRequest(BaseModel):
    """Admin request to approve a return and optionally attach return shipment tracking."""

    items: list[ReturnItemApprovalInput] | None = None
    return_carrier_code: str | None = Field(default=None, max_length=32)
    return_tracking_number: str | None = Field(default=None, max_length=128)
    return_shipment_reference: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=1000)


class ReturnRejectRequest(BaseModel):
    """Admin request to reject a return with a mandatory reason."""

    rejection_reason: str = Field(min_length=3, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class ReturnItemReceiveInput(BaseModel):
    """Optional per-item received quantity recorded at warehouse receipt."""

    order_item_id: uuid.UUID
    quantity_received: int = Field(ge=0, le=10000)


class ReturnReceiveRequest(BaseModel):
    """Admin request marking returned physical items as received."""

    items: list[ReturnItemReceiveInput] | None = None
    notes: str | None = Field(default=None, max_length=1000)


class ReturnInspectItemInput(BaseModel):
    """Warehouse inspection result for a single return item."""

    order_item_id: uuid.UUID
    quantity_accepted: int = Field(ge=0, le=10000)
    quantity_rejected: int = Field(ge=0, le=10000)
    condition: ReturnItemCondition
    inspection_notes: str | None = Field(default=None, max_length=1000)


class ReturnInspectRequest(BaseModel):
    """Admin inspection submission for a received return."""

    items: list[ReturnInspectItemInput] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=1000)


class ReturnCompleteRequest(BaseModel):
    """Admin request to finalize a return."""

    notes: str | None = Field(default=None, max_length=1000)


class ReturnItemResponse(BaseModel):
    """Serialized return item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_item_id: uuid.UUID
    quantity_requested: int
    quantity_approved: int
    quantity_received: int
    quantity_accepted: int
    quantity_rejected: int
    quantity_restocked: int
    condition: str | None
    inspection_notes: str | None
    created_at: datetime
    updated_at: datetime


class ReturnStatusHistoryResponse(BaseModel):
    """Serialized append-only return status history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    return_request_id: uuid.UUID
    previous_status: str | None
    new_status: str
    reason: str | None
    notes: str | None
    changed_by: uuid.UUID | None
    created_at: datetime


class ReturnRequestResponse(BaseModel):
    """Serialized return request with items and audit history."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    return_number: str
    order_id: uuid.UUID
    user_id: uuid.UUID
    status: ReturnStatus
    return_reason: ReturnReason
    customer_description: str | None
    return_carrier_code: str | None
    return_tracking_number: str | None
    return_shipment_reference: str | None
    requested_at: datetime
    approved_at: datetime | None
    rejected_at: datetime | None
    received_at: datetime | None
    inspected_at: datetime | None
    completed_at: datetime | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime
    items: list[ReturnItemResponse]
    status_history: list[ReturnStatusHistoryResponse]


class ReturnListResponse(BaseModel):
    """Paginated list of return requests."""

    items: list[ReturnRequestResponse]
    total: int
    limit: int
    offset: int
