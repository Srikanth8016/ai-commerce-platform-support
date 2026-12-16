"""Pydantic v2 schemas for product reviews, votes, reports, moderation, and summaries."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.reviews.models import (
    ModerationStatus,
    ReportReason,
    ReportStatus,
    VoteType,
)


class ReviewImageInput(BaseModel):
    """Metadata for a review image (URL-only; compatible with future S3 storage)."""

    image_url: str = Field(min_length=8, max_length=512)
    storage_key: str | None = Field(default=None, max_length=255)
    alt_text: str | None = Field(default=None, max_length=255)
    file_size_bytes: int | None = Field(default=None, gt=0, le=5 * 1024 * 1024)
    display_order: int = Field(default=0, ge=0, le=50)

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str) -> str:
        """Restrict review image URLs to HTTP/HTTPS."""
        cleaned = value.strip()
        if not cleaned.startswith(("https://", "http://")):
            raise ValueError("Review image_url must use http:// or https://.")
        return cleaned


class ReviewCreateRequest(BaseModel):
    """Customer request to submit a product review."""

    rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=2, max_length=200)
    comment: str = Field(min_length=5, max_length=5000)
    order_item_id: uuid.UUID | None = None
    images: list[ReviewImageInput] = Field(default_factory=list, max_length=5)


class ReviewUpdateRequest(BaseModel):
    """Customer request to update their own review (moderation fields excluded)."""

    rating: int | None = Field(default=None, ge=1, le=5)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    comment: str | None = Field(default=None, min_length=5, max_length=5000)


class ReviewVoteRequest(BaseModel):
    """Customer helpful/unhelpful vote request."""

    vote_type: VoteType


class ReviewReportCreateRequest(BaseModel):
    """Customer request to report an inappropriate review."""

    reason: ReportReason
    description: str | None = Field(default=None, max_length=1000)


class ReviewApproveRequest(BaseModel):
    """Admin request to approve or restore a review."""

    reason: str | None = Field(default="Approved by moderator", max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class ReviewModerationReasonRequest(BaseModel):
    """Admin request requiring an explicit reason for rejecting or hiding a review."""

    reason: str = Field(min_length=3, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class ReviewReportResolveRequest(BaseModel):
    """Admin request to resolve or dismiss a review report."""

    status: ReportStatus
    resolution_notes: str | None = Field(default=None, max_length=1000)


class ReviewImageResponse(BaseModel):
    """Serialized review image metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    image_url: str
    alt_text: str | None
    display_order: int
    created_at: datetime


class ReviewModerationHistoryResponse(BaseModel):
    """Serialized append-only moderation history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID
    previous_status: str | None
    new_status: str
    reason: str | None
    notes: str | None
    changed_by: uuid.UUID | None
    created_at: datetime


class PublicReviewResponse(BaseModel):
    """Public review view (excludes private user and internal moderation fields)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    rating: int
    title: str
    comment: str
    is_verified_purchase: bool
    helpful_count: int
    unhelpful_count: int
    images: list[ReviewImageResponse]
    created_at: datetime
    updated_at: datetime


class CustomerReviewResponse(PublicReviewResponse):
    """Author's own review view including moderation status."""

    user_id: uuid.UUID
    order_item_id: uuid.UUID | None
    moderation_status: ModerationStatus
    is_visible: bool


class AdminReviewResponse(CustomerReviewResponse):
    """Full administrative review view including reports count and moderation audit trail."""

    is_deleted: bool
    reported_count: int
    moderation_history: list[ReviewModerationHistoryResponse]


class PublicReviewListResponse(BaseModel):
    """Paginated public review list."""

    items: list[PublicReviewResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminReviewListResponse(BaseModel):
    """Paginated admin review list."""

    items: list[AdminReviewResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReviewReportResponse(BaseModel):
    """Serialized review report for admin investigation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID
    reported_by: uuid.UUID
    reason: ReportReason
    description: str | None
    status: ReportStatus
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    resolution_notes: str | None
    created_at: datetime


class ReviewReportListResponse(BaseModel):
    """Paginated list of review reports."""

    items: list[ReviewReportResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ProductRatingSummaryResponse(BaseModel):
    """Public SQL-computed product rating distribution."""

    product_id: uuid.UUID
    average_rating: Decimal
    total_reviews: int
    verified_purchase_count: int
    five_star_count: int
    four_star_count: int
    three_star_count: int
    two_star_count: int
    one_star_count: int
    five_star_pct: Decimal
    four_star_pct: Decimal
    three_star_pct: Decimal
    two_star_pct: Decimal
    one_star_pct: Decimal


class AdminReviewSummaryResponse(BaseModel):
    """Admin moderation and rating overview."""

    total_reviews: int
    pending_reviews: int
    approved_reviews: int
    rejected_reviews: int
    hidden_reviews: int
    pending_reports: int
    average_rating: Decimal
