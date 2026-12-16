"""SQLAlchemy ORM models for product reviews, images, votes, reports, and moderation."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ModerationStatus(StrEnum):
    """Visibility and moderation lifecycle states for a product review."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    HIDDEN = "hidden"


class VoteType(StrEnum):
    """Helpful vote polarity."""

    HELPFUL = "helpful"
    UNHELPFUL = "unhelpful"


class ReportReason(StrEnum):
    """Reasons a customer can flag a review."""

    SPAM = "spam"
    ABUSIVE_CONTENT = "abusive_content"
    FAKE_REVIEW = "fake_review"
    IRRELEVANT = "irrelevant"
    INAPPROPRIATE_IMAGE = "inappropriate_image"
    OTHER = "other"


class ReportStatus(StrEnum):
    """Investigation status for a review report."""

    PENDING = "pending"
    REVIEWED = "reviewed"
    DISMISSED = "dismissed"
    ACTION_TAKEN = "action_taken"


class ProductReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer product review with backend-derived verified purchase and moderation."""

    __tablename__ = "product_reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="rating_range"),
        CheckConstraint(
            "helpful_count >= 0 AND unhelpful_count >= 0 AND reported_count >= 0",
            name="counts_non_negative",
        ),
        CheckConstraint(
            "moderation_status IN ('pending', 'approved', 'rejected', 'hidden')",
            name="valid_moderation_status",
        ),
        Index(
            "uq_product_reviews_user_product_active",
            "user_id",
            "product_id",
            unique=True,
            postgresql_where=text("is_deleted = false"),
        ),
        Index(
            "ix_product_reviews_product_public",
            "product_id",
            "moderation_status",
            "is_visible",
            "is_deleted",
        ),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    order_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("order_items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    is_verified_purchase: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    moderation_status: Mapped[str] = mapped_column(
        String(24),
        default=ModerationStatus.PENDING,
        server_default=text("'pending'"),
        index=True,
        nullable=False,
    )
    is_visible: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        index=True,
        nullable=False,
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        index=True,
        nullable=False,
    )
    helpful_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    unhelpful_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    reported_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    images: Mapped[list["ReviewImage"]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ReviewImage.display_order",
        lazy="selectin",
    )
    moderation_history: Mapped[list["ReviewModerationHistory"]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ReviewModerationHistory.created_at",
        lazy="selectin",
    )


class ReviewImage(Base, UUIDPrimaryKeyMixin):
    """Review image metadata compatible with future S3-compatible object storage."""

    __tablename__ = "review_images"

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    image_url: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    alt_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    review: Mapped["ProductReview"] = relationship(back_populates="images")


class ReviewHelpfulVote(Base, UUIDPrimaryKeyMixin):
    """Unique per-user helpful or unhelpful vote on a review."""

    __tablename__ = "review_helpful_votes"
    __table_args__ = (
        UniqueConstraint(
            "review_id",
            "user_id",
            name="uq_review_helpful_votes_review_user",
        ),
        CheckConstraint(
            "vote_type IN ('helpful', 'unhelpful')",
            name="valid_vote_type",
        ),
    )

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    vote_type: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ReviewReport(Base, UUIDPrimaryKeyMixin):
    """Customer report flagging an inappropriate review for admin investigation."""

    __tablename__ = "review_reports"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('spam', 'abusive_content', 'fake_review', 'irrelevant', "
            "'inappropriate_image', 'other')",
            name="valid_reason",
        ),
        CheckConstraint(
            "status IN ('pending', 'reviewed', 'dismissed', 'action_taken')",
            name="valid_status",
        ),
        Index(
            "uq_review_reports_pending_user",
            "review_id",
            "reported_by",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reported_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24),
        default=ReportStatus.PENDING,
        server_default=text("'pending'"),
        index=True,
        nullable=False,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )


class ReviewModerationHistory(Base, UUIDPrimaryKeyMixin):
    """Append-only audit trail of moderation decisions."""

    __tablename__ = "review_moderation_history"

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    review: Mapped["ProductReview"] = relationship(back_populates="moderation_history")
