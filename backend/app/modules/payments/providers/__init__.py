"""Payment provider factory and abstractions."""

from app.core.config import Settings, get_settings
from app.core.exceptions import BadRequestError
from app.modules.payments.providers.base import (
    PaymentProvider,
    ProviderError,
    ProviderPaymentResult,
    ProviderRefundResult,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ProviderWebhookEvent,
    WebhookPayloadError,
    WebhookSignatureError,
)
from app.modules.payments.providers.sandbox import SandboxPaymentProvider, sign_sandbox_webhook


def get_payment_provider(
    provider_name: str | None = None,
    *,
    settings: Settings | None = None,
) -> PaymentProvider:
    """Resolve the configured PaymentProvider adapter."""
    cfg = settings or get_settings()
    target = (provider_name or cfg.PAYMENT_PROVIDER).strip().lower()
    if target == "sandbox":
        secret = (
            cfg.PAYMENT_WEBHOOK_SECRET.get_secret_value()
            if cfg.PAYMENT_WEBHOOK_SECRET is not None
            else "dev-sandbox-webhook-secret"
        )
        return SandboxPaymentProvider(
            webhook_secret=secret,
            timeout_seconds=cfg.PAYMENT_TIMEOUT_SECONDS,
        )
    raise BadRequestError(f"Unsupported payment provider: '{target}'.")


__all__ = [
    "PaymentProvider",
    "ProviderError",
    "ProviderPaymentResult",
    "ProviderRefundResult",
    "ProviderRejectedError",
    "ProviderTimeoutError",
    "ProviderUnavailableError",
    "ProviderWebhookEvent",
    "SandboxPaymentProvider",
    "WebhookPayloadError",
    "WebhookSignatureError",
    "get_payment_provider",
    "sign_sandbox_webhook",
]
