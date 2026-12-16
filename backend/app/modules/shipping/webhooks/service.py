"""Idempotent carrier webhook verification and tracking event processing."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.logging import get_logger
from app.modules.shipping.models import (
    ShipmentStatus,
    ShipmentTrackingEvent,
    ShippingWebhookEvent,
    ShippingWebhookStatus,
    TrackingEventSource,
)
from app.modules.shipping.providers.base import (
    CarrierWebhookEvent,
    ShippingProvider,
    ShippingWebhookPayloadError,
    ShippingWebhookSignatureError,
)
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.schemas import ShippingWebhookAckResponse
from app.modules.shipping.service import ShippingService
from app.modules.shipping.transitions import parse_shipment_status, validate_shipment_transition

logger = get_logger(__name__)

_PROTECTED_TERMINAL_STATUSES = frozenset(
    {
        ShipmentStatus.DELIVERED,
        ShipmentStatus.RETURNED_TO_SENDER,
        ShipmentStatus.CANCELLED,
    }
)


class ShippingWebhookService:
    """Verifies, deduplicates, and processes inbound carrier tracking webhooks."""

    def __init__(self, session: AsyncSession, provider: ShippingProvider) -> None:
        self._session = session
        self._provider = provider
        self._shipments = ShippingRepository(session)
        self._shipping_service = ShippingService(session=session, provider=provider)

    async def process_webhook(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> ShippingWebhookAckResponse:
        """Verify signature, deduplicate event ID, and apply tracking update."""
        try:
            self._provider.verify_webhook_signature(raw_body=raw_body, headers=headers)
        except ShippingWebhookSignatureError as exc:
            logger.warning(
                "shipping.webhook_signature_invalid",
                carrier_code=self._provider.carrier_code,
            )
            raise UnauthorizedError(str(exc)) from exc

        try:
            parsed = self._provider.parse_webhook_event(raw_body=raw_body)
        except ShippingWebhookPayloadError as exc:
            raise BadRequestError(str(exc)) from exc

        payload_hash = hashlib.sha256(raw_body).hexdigest()
        event_row = await self._shipments.get_webhook_event(
            self._provider.carrier_code,
            parsed.provider_event_id,
            for_update=True,
        )

        if event_row is not None:
            if event_row.processing_status in {
                ShippingWebhookStatus.PROCESSED,
                ShippingWebhookStatus.IGNORED,
            }:
                return ShippingWebhookAckResponse(
                    status="ok",
                    provider=self._provider.carrier_code,
                    provider_event_id=parsed.provider_event_id,
                    processing_status=ShippingWebhookStatus(event_row.processing_status),
                )
        else:
            event_row = ShippingWebhookEvent(
                provider=self._provider.carrier_code,
                provider_event_id=parsed.provider_event_id,
                event_type=parsed.event_type,
                payload_hash=payload_hash,
                sanitized_summary=parsed.sanitized_summary,
                processing_status=ShippingWebhookStatus.PROCESSING,
            )
            try:
                async with self._session.begin_nested():
                    await self._shipments.add_webhook_event(event_row)
            except IntegrityError:
                existing = await self._shipments.get_webhook_event(
                    self._provider.carrier_code,
                    parsed.provider_event_id,
                    for_update=True,
                )
                if existing is not None:
                    return ShippingWebhookAckResponse(
                        status="ok",
                        provider=self._provider.carrier_code,
                        provider_event_id=parsed.provider_event_id,
                        processing_status=ShippingWebhookStatus(existing.processing_status),
                    )
                raise

        event_row.processing_status = ShippingWebhookStatus.PROCESSING
        event_row.error_message = None

        try:
            final_status, note = await self._apply_event(parsed)
            event_row.processing_status = final_status
            event_row.processed_at = datetime.now(UTC)
            event_row.error_message = note
            await self._shipments.save_webhook_event(event_row)
            await self._session.commit()
        except Exception as exc:
            await self._session.rollback()
            retry_row = await self._shipments.get_webhook_event(
                self._provider.carrier_code,
                parsed.provider_event_id,
                for_update=True,
            )
            if retry_row is not None:
                retry_row.processing_status = ShippingWebhookStatus.FAILED
                retry_row.error_message = str(exc)[:500]
                await self._shipments.save_webhook_event(retry_row)
                await self._session.commit()
            raise

        return ShippingWebhookAckResponse(
            status="ok",
            provider=self._provider.carrier_code,
            provider_event_id=parsed.provider_event_id,
            processing_status=ShippingWebhookStatus(event_row.processing_status),
        )

    async def _apply_event(
        self,
        event: CarrierWebhookEvent,
    ) -> tuple[ShippingWebhookStatus, str | None]:
        shipment = await self._shipments.get_by_carrier_ref(
            self._provider.carrier_code,
            carrier_shipment_id=event.carrier_shipment_id,
            tracking_number=event.tracking_number,
            for_update=True,
        )
        if shipment is None:
            return (
                ShippingWebhookStatus.IGNORED,
                "No local shipment matches carrier reference.",
            )

        current = parse_shipment_status(shipment.status)
        if current in _PROTECTED_TERMINAL_STATUSES:
            return (
                ShippingWebhookStatus.IGNORED,
                f"Stale event ignored; shipment is already '{current.value}'.",
            )

        if current != event.target_status:
            try:
                validate_shipment_transition(current, event.target_status)
            except ConflictError as exc:
                return ShippingWebhookStatus.IGNORED, str(exc)

            shipment.status = event.target_status.value
            if event.target_status == ShipmentStatus.DELIVERED:
                shipment.delivered_at = event.event_timestamp
            elif event.target_status == ShipmentStatus.CANCELLED:
                shipment.cancelled_at = event.event_timestamp

        already_logged = await self._shipments.has_tracking_event_by_provider_id(
            shipment.id,
            event.provider_event_id,
        )
        if not already_logged:
            await self._shipments.add_tracking_event(
                ShipmentTrackingEvent(
                    shipment_id=shipment.id,
                    event_code=event.event_code,
                    status=event.target_status.value,
                    description=event.description,
                    location=event.location,
                    event_timestamp=event.event_timestamp,
                    source=TrackingEventSource.CARRIER,
                    provider_event_id=event.provider_event_id,
                )
            )

        await self._shipments.save(shipment)
        await self._shipping_service.recalculate_order_fulfillment(
            order_id=shipment.order_id,
            actor_id=None,
        )
        return ShippingWebhookStatus.PROCESSED, None
