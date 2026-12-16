"""Customer, public, and admin FastAPI routers for product reviews and moderation."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.reviews.models import ModerationStatus, ReportStatus
from app.modules.reviews.schemas import (
    AdminReviewListResponse,
    AdminReviewResponse,
    AdminReviewSummaryResponse,
    CustomerReviewResponse,
    ProductRatingSummaryResponse,
    PublicReviewListResponse,
    PublicReviewResponse,
    ReviewApproveRequest,
    ReviewCreateRequest,
    ReviewModerationReasonRequest,
    ReviewReportCreateRequest,
    ReviewReportListResponse,
    ReviewReportResolveRequest,
    ReviewReportResponse,
    ReviewUpdateRequest,
    ReviewVoteRequest,
)
from app.modules.reviews.service import ReviewService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

product_reviews_router = APIRouter(prefix="/products/{product_id}", tags=["Reviews"])
router = APIRouter(prefix="/reviews", tags=["Reviews"])
admin_router = APIRouter(prefix="/admin/reviews", tags=["Admin Reviews"])


def get_review_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReviewService:
    """Provide a ReviewService bound to the current request session."""
    return ReviewService(session)


@product_reviews_router.post(
    "/reviews",
    response_model=CustomerReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a product review",
    responses={
        400: {"description": "Invalid review or order item"},
        401: {"description": "Unauthorized"},
        404: {"description": "Product not found"},
        409: {"description": "Duplicate review or unverified purchase blocked by policy"},
    },
)
async def submit_product_review(
    product_id: uuid.UUID,
    payload: ReviewCreateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> CustomerReviewResponse:
    """Submit a customer review with backend verified-purchase validation."""
    return await service.submit_review(
        product_id=product_id,
        user_id=current_user.id,
        payload=payload,
    )


@product_reviews_router.get(
    "/reviews",
    response_model=PublicReviewListResponse,
    status_code=status.HTTP_200_OK,
    summary="List approved public reviews for a product",
)
async def list_product_reviews(
    product_id: uuid.UUID,
    service: Annotated[ReviewService, Depends(get_review_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
    verified_purchase: Annotated[bool | None, Query()] = None,
    sort_by: Annotated[
        Literal["created_at", "rating", "helpful_count"], Query()
    ] = "created_at",
    sort_order: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> PublicReviewListResponse:
    """List approved, visible reviews for a product."""
    return await service.list_public_reviews(
        product_id=product_id,
        rating=rating,
        verified_purchase=verified_purchase,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@product_reviews_router.get(
    "/rating-summary",
    response_model=ProductRatingSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get SQL-computed product rating summary and star distribution",
)
async def get_product_rating_summary(
    product_id: uuid.UUID,
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ProductRatingSummaryResponse:
    """Retrieve weighted average rating, total count, and star distribution."""
    return await service.get_product_rating_summary(product_id=product_id)


@router.get(
    "/{review_id}",
    response_model=PublicReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a public approved review",
    responses={404: {"description": "Review not found"}},
)
async def get_public_review(
    review_id: uuid.UUID,
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> PublicReviewResponse:
    """Retrieve a single approved, visible review."""
    return await service.get_public_review(review_id=review_id)


@router.patch(
    "/{review_id}",
    response_model=CustomerReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Update own review",
    responses={404: {"description": "Review not found"}},
)
async def update_my_review(
    review_id: uuid.UUID,
    payload: ReviewUpdateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> CustomerReviewResponse:
    """Update own review (returns to moderation queue per policy)."""
    return await service.update_own_review(
        review_id=review_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete own review",
    responses={404: {"description": "Review not found"}},
)
async def delete_my_review(
    review_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> None:
    """Soft-delete own review while preserving audit history."""
    await service.delete_own_review(review_id=review_id, user_id=current_user.id)


@router.post(
    "/{review_id}/vote",
    response_model=PublicReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit or change helpful/unhelpful vote on a review",
)
async def vote_on_review(
    review_id: uuid.UUID,
    payload: ReviewVoteRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> PublicReviewResponse:
    """Submit or change a helpful/unhelpful vote (cannot vote on own review)."""
    return await service.vote_review(
        review_id=review_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.delete(
    "/{review_id}/vote",
    response_model=PublicReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove own vote from a review",
)
async def remove_review_vote(
    review_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> PublicReviewResponse:
    """Remove the authenticated user's vote from a review."""
    return await service.remove_vote(review_id=review_id, user_id=current_user.id)


@router.post(
    "/{review_id}/report",
    response_model=ReviewReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report an inappropriate review",
)
async def report_review(
    review_id: uuid.UUID,
    payload: ReviewReportCreateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewReportResponse:
    """Flag a public review for administrator investigation."""
    return await service.report_review(
        review_id=review_id,
        user_id=current_user.id,
        payload=payload,
    )


@admin_router.get(
    "/reports",
    response_model=ReviewReportListResponse,
    status_code=status.HTTP_200_OK,
    summary="List review reports (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REVIEWS_READ))],
)
async def list_review_reports(
    service: Annotated[ReviewService, Depends(get_review_service)],
    report_status: Annotated[ReportStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ReviewReportListResponse:
    """List review reports for moderation staff."""
    return await service.list_reports(
        status=report_status,
        page=page,
        page_size=page_size,
    )


@admin_router.post(
    "/reports/{report_id}/resolve",
    response_model=ReviewReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Resolve or dismiss a review report (Admin only)",
)
async def resolve_review_report(
    report_id: uuid.UUID,
    payload: ReviewReportResolveRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REVIEWS_MODERATE)),
    ],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewReportResponse:
    """Resolve or dismiss a pending review report."""
    return await service.resolve_report(
        report_id=report_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.get(
    "/summary",
    response_model=AdminReviewSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get moderation and rating overview (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REVIEWS_READ))],
)
async def get_admin_review_summary(
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> AdminReviewSummaryResponse:
    """Return review moderation queue counts and overall rating average."""
    return await service.get_admin_summary()


@admin_router.get(
    "",
    response_model=AdminReviewListResponse,
    status_code=status.HTTP_200_OK,
    summary="List reviews with moderation filters (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REVIEWS_READ))],
)
async def list_admin_reviews(
    service: Annotated[ReviewService, Depends(get_review_service)],
    product_id: Annotated[uuid.UUID | None, Query()] = None,
    moderation_status: Annotated[ModerationStatus | None, Query()] = None,
    include_deleted: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminReviewListResponse:
    """List reviews for moderation staff."""
    return await service.list_admin_reviews(
        product_id=product_id,
        moderation_status=moderation_status,
        include_deleted=include_deleted,
        page=page,
        page_size=page_size,
    )


@admin_router.get(
    "/{review_id}",
    response_model=AdminReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full review details and moderation audit trail (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REVIEWS_READ))],
)
async def get_admin_review(
    review_id: uuid.UUID,
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> AdminReviewResponse:
    """Retrieve full review details for moderation staff."""
    return await service.get_admin_review(review_id=review_id)


@admin_router.post(
    "/{review_id}/approve",
    response_model=AdminReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve a review for public display (Admin only)",
)
async def approve_review(
    review_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REVIEWS_MODERATE)),
    ],
    service: Annotated[ReviewService, Depends(get_review_service)],
    payload: ReviewApproveRequest | None = None,
) -> AdminReviewResponse:
    """Approve a pending or rejected review."""
    return await service.approve_review(
        review_id=review_id,
        actor_id=current_user.id,
        payload=payload or ReviewApproveRequest(),
    )


@admin_router.post(
    "/{review_id}/reject",
    response_model=AdminReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject a review with mandatory reason (Admin only)",
)
async def reject_review(
    review_id: uuid.UUID,
    payload: ReviewModerationReasonRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REVIEWS_MODERATE)),
    ],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> AdminReviewResponse:
    """Reject a review and record moderation reason."""
    return await service.reject_review(
        review_id=review_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.post(
    "/{review_id}/hide",
    response_model=AdminReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Hide an approved review with mandatory reason (Admin only)",
)
async def hide_review(
    review_id: uuid.UUID,
    payload: ReviewModerationReasonRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REVIEWS_MODERATE)),
    ],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> AdminReviewResponse:
    """Hide a review from public visibility."""
    return await service.hide_review(
        review_id=review_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.post(
    "/{review_id}/restore",
    response_model=AdminReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Restore a hidden or rejected review to approved (Admin only)",
)
async def restore_review(
    review_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REVIEWS_MODERATE)),
    ],
    service: Annotated[ReviewService, Depends(get_review_service)],
    payload: ReviewApproveRequest | None = None,
) -> AdminReviewResponse:
    """Restore an eligible hidden or rejected review."""
    return await service.approve_review(
        review_id=review_id,
        actor_id=current_user.id,
        payload=payload or ReviewApproveRequest(reason="Restored by moderator"),
    )
