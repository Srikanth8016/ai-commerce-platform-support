"""Shipping carrier provider factory and abstractions."""

from app.core.config import Settings, get_settings
from app.core.exceptions import BadRequestError
from app.modules.shipping.providers.base import (
    CarrierError,
    CarrierRejectedError,
    CarrierShipmentResult,
    CarrierTimeoutError,
    CarrierUnavailableError,
    CarrierWebhookEvent,
    ShippingProvider,
    ShippingWebhookPayloadError,
    ShippingWebhookSignatureError,
)
from app.modules.shipping.providers.sandbox import SandboxShippingProvider, sign_shipping_webhook


def get_shipping_provider(
    provider_name: str | None = None,
    *,
    settings: Settings | None = None,
) -> ShippingProvider:
    """Resolve the configured ShippingProvider adapter."""
    cfg = settings or get_settings()
    target = (provider_name or cfg.SHIPPING_PROVIDER).strip().lower()
    if target == "sandbox":
        secret = (
            cfg.SHIPPING_WEBHOOK_SECRET.get_secret_value()
            if cfg.SHIPPING_WEBHOOK_SECRET is not None
            else "dev-sandbox-shipping-webhook-secret"
        )
        return SandboxShippingProvider(
            webhook_secret=secret,
            base_url=cfg.SHIPPING_BASE_URL,
            timeout_seconds=cfg.SHIPPING_TIMEOUT_SECONDS,
        )
    raise BadRequestError(f"Unsupported shipping carrier provider: '{target}'.")


__all__ = [
    "CarrierError",
    "CarrierRejectedError",
    "CarrierShipmentResult",
    "CarrierTimeoutError",
    "CarrierUnavailableError",
    "CarrierWebhookEvent",
    "SandboxShippingProvider",
    "ShippingProvider",
    "ShippingWebhookPayloadError",
    "ShippingWebhookSignatureError",
    "get_shipping_provider",
    "sign_shipping_webhook",
]
