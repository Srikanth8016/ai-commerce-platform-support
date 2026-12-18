"""RBAC-protected FastAPI endpoints for HITL Approval Queue and Decisions."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.approvals.models import HITLApprovalStatus
from app.ai.approvals.schemas import (
    ApprovalAssignRequest,
    ApprovalDecisionRequest,
    ApprovalHistoryResponse,
    ApprovalListResponse,
    ApprovalResponse,
)
from app.ai.approvals.service import HITLApprovalService
from app.core.database import get_db_session
from app.modules.auth.dependencies import require_roles
from app.modules.users.models import User

approvals_router = APIRouter(prefix="/approvals", tags=["HITL Approvals"])


def _get_approval_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> HITLApprovalService:
    return HITLApprovalService(session=session)


@approvals_router.get(
    "",
    response_model=ApprovalListResponse,
    status_code=status.HTTP_200_OK,
    summary="List HITL approval queue",
)
async def list_approvals(
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
    approval_status: Annotated[HITLApprovalStatus | None, Query()] = None,
    operation_type: Annotated[str | None, Query()] = None,
    assigned_reviewer_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApprovalListResponse:
    return await service.list_approvals(
        status=approval_status,
        operation_type=operation_type,
        assigned_reviewer_id=assigned_reviewer_id,
        limit=limit,
        offset=offset,
    )


@approvals_router.get(
    "/{approval_id}",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Get HITL approval request details",
)
async def get_approval(
    approval_id: uuid.UUID,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.get_approval(approval_id)


@approvals_router.post(
    "/{approval_id}/assign",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign an approval request to a human reviewer",
)
async def assign_approval(
    approval_id: uuid.UUID,
    payload: ApprovalAssignRequest,
    current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.assign_reviewer(
        approval_id=approval_id,
        reviewer_id=payload.reviewer_id,
        actor_id=current_user.id,
    )


@approvals_router.post(
    "/{approval_id}/approve",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve a pending HITL request",
)
async def approve_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.decide(
        approval_id=approval_id,
        decision=HITLApprovalStatus.APPROVED,
        reviewer_id=current_user.id,
        comment=payload.comment,
        is_human_authorized=True,
    )


@approvals_router.post(
    "/{approval_id}/reject",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject a pending HITL request",
)
async def reject_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.decide(
        approval_id=approval_id,
        decision=HITLApprovalStatus.REJECTED,
        reviewer_id=current_user.id,
        comment=payload.comment,
        is_human_authorized=True,
    )


@approvals_router.post(
    "/{approval_id}/request-changes",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Request changes or more information on a pending HITL request",
)
async def request_approval_changes(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.decide(
        approval_id=approval_id,
        decision=HITLApprovalStatus.CHANGES_REQUESTED,
        reviewer_id=current_user.id,
        comment=payload.comment,
        is_human_authorized=True,
    )


@approvals_router.post(
    "/{approval_id}/cancel",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an approval request",
)
async def cancel_approval(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> ApprovalResponse:
    return await service.cancel(
        approval_id=approval_id,
        actor_id=current_user.id,
        comment=payload.comment,
    )


@approvals_router.get(
    "/{approval_id}/history",
    response_model=list[ApprovalHistoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get immutable decision history for an approval request",
)
async def get_approval_history(
    approval_id: uuid.UUID,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[HITLApprovalService, Depends(_get_approval_service)],
) -> list[ApprovalHistoryResponse]:
    return await service.get_history(approval_id)
