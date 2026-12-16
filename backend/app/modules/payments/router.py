"""Customer, webhook, and admin FastAPI routers for payment management."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.payments.models import PaymentStatus
from app.modules.payments.providers import PaymentProvider, get_payment_provider
from app.modules.payments.reconciliation import PaymentReconciliationService
from app.modules.payments.schemas import (
    PaymentIntentCreateRequest,
    PaymentListResponse,
    PaymentResponse,
    PaymentTransactionResponse,
    ReconciliationReportResponse,
    WebhookAckResponse,
)
from app.modules.payments.service import PaymentService
from app.modules.payments.webhooks import WebhookService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/payments", tags=["Payments"])
admin_router = APIRouter(prefix="/admin/payments", tags=["Admin Payments"])


def get_configured_payment_provider() -> PaymentProvider:
    """Dependency returning the configured PaymentProvider adapter."""
    return get_payment_provider()


def get_payment_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[PaymentProvider, Depends(get_configured_payment_provider)],
) -> PaymentService:
    """Provide a PaymentService bound to the current request session and provider."""
    return PaymentService(session=session, provider=provider)


@router.post(
    "/intent",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a payment intent for an eligible customer order",
    responses={
        400: {"description": "Provider rejected payment intent"},
        401: {"description": "Unauthorized"},
        404: {"description": "Order not found"},
        409: {"description": "Order cancelled, already paid, or idempotency mismatch"},
        503: {"description": "Payment provider unavailable"},
    },
)
async def create_payment_intent(
    payload: PaymentIntentCreateRequest,
    response: Response,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Initiate a payment intent using persisted order amount and currency."""
    payment, created = await service.create_payment_intent(
        user_id=current_user.id,
        payload=payload,
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return payment


@router.get(
    "/order/{order_id}",
    response_model=list[PaymentResponse],
    status_code=status.HTTP_200_OK,
    summary="List payment attempts for an authenticated customer's order",
    responses={404: {"description": "Order not found"}},
)
async def list_order_payments(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> list[PaymentResponse]:
    """Return payment attempts associated with a customer's order."""
    return await service.list_customer_order_payments(
        order_id=order_id,
        user_id=current_user.id,
    )


@router.post(
    "/webhooks/{provider}",
    response_model=WebhookAckResponse,
    status_code=status.HTTP_200_OK,
    summary="Receive and verify provider payment webhooks",
    responses={
        400: {"description": "Malformed webhook payload or unsupported provider"},
        401: {"description": "Invalid webhook signature or expired timestamp"},
    },
)
async def receive_payment_webhook(
    provider: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> WebhookAckResponse:
    """Verify raw webhook signature and process provider event idempotently."""
    raw_body = await request.body()
    adapter = get_payment_provider(provider)
    webhook_service = WebhookService(session=session, provider=adapter)
    return await webhook_service.process_webhook(
        raw_body=raw_body,
        headers=request.headers,
    )


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an authenticated customer's payment by ID",
    responses={404: {"description": "Payment not found"}},
)
async def get_my_payment(
    payment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Retrieve payment details with customer ownership enforcement."""
    return await service.get_customer_payment(
        payment_id=payment_id,
        user_id=current_user.id,
    )


@router.post(
    "/{payment_id}/authorize",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Authorize a pending payment intent",
    responses={
        400: {"description": "Authorization declined by provider"},
        404: {"description": "Payment not found"},
        409: {"description": "Invalid payment state transition"},
        503: {"description": "Payment provider unavailable"},
    },
)
async def authorize_payment(
    payment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Authorize a payment intent through the configured provider adapter."""
    return await service.authorize_payment(
        payment_id=payment_id,
        user_id=current_user.id,
    )


@router.post(
    "/{payment_id}/capture",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Capture an authorized payment",
    responses={
        400: {"description": "Capture declined by provider"},
        404: {"description": "Payment not found"},
        409: {"description": "Payment not authorized or already captured"},
        503: {"description": "Payment provider unavailable"},
    },
)
async def capture_payment(
    payment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Capture an authorized payment and mark the order paid."""
    return await service.capture_payment(
        payment_id=payment_id,
        user_id=current_user.id,
    )


@router.post(
    "/{payment_id}/cancel",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an eligible pending or authorized payment",
    responses={
        404: {"description": "Payment not found"},
        409: {"description": "Invalid payment state transition"},
        503: {"description": "Payment provider unavailable"},
    },
)
async def cancel_payment(
    payment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Cancel a pending or authorized payment."""
    return await service.cancel_payment(
        payment_id=payment_id,
        user_id=current_user.id,
    )


@admin_router.get(
    "/reconciliation",
    response_model=ReconciliationReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate non-destructive payment reconciliation report (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.PAYMENTS_RECONCILE))],
)
async def get_reconciliation_report(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[PaymentProvider, Depends(get_configured_payment_provider)],
    stale_pending_minutes: Annotated[int, Query(ge=1, le=1440)] = 30,
) -> ReconciliationReportResponse:
    """Compare local payment records against provider state without mutating data."""
    reconciler = PaymentReconciliationService(session=session, provider=provider)
    return await reconciler.generate_report(stale_pending_minutes=stale_pending_minutes)


@admin_router.get(
    "",
    response_model=PaymentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List payments with filters (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.PAYMENTS_READ))],
)
async def list_admin_payments(
    service: Annotated[PaymentService, Depends(get_payment_service)],
    order_id: Annotated[uuid.UUID | None, Query()] = None,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
    payment_status: Annotated[PaymentStatus | None, Query(alias="status")] = None,
    provider: Annotated[str | None, Query(max_length=32)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaymentListResponse:
    """List paginated payment records for authorized staff."""
    return await service.list_admin_payments(
        order_id=order_id,
        user_id=user_id,
        status=payment_status,
        provider=provider,
        limit=limit,
        offset=offset,
    )


@admin_router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get payment details (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.PAYMENTS_READ))],
    responses={404: {"description": "Payment not found"}},
)
async def get_admin_payment(
    payment_id: uuid.UUID,
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> PaymentResponse:
    """Retrieve payment details for authorized staff."""
    return await service.get_admin_payment(payment_id=payment_id)


@admin_router.get(
    "/{payment_id}/transactions",
    response_model=list[PaymentTransactionResponse],
    status_code=status.HTTP_200_OK,
    summary="Get immutable payment transaction history (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.PAYMENTS_READ))],
    responses={404: {"description": "Payment not found"}},
)
async def get_admin_payment_transactions(
    payment_id: uuid.UUID,
    service: Annotated[PaymentService, Depends(get_payment_service)],
) -> list[PaymentTransactionResponse]:
    """Retrieve audit transaction history for a payment."""
    return await service.list_admin_payment_transactions(payment_id=payment_id)
