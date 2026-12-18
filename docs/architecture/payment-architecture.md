# Payment Management Architecture (Phase 3.5)

> **Status:** Phase 3.5 Implemented (`payments`, `payment_transactions`, `webhook_events`, `SandboxPaymentProvider`, HMAC-SHA256 webhook verification, non-destructive reconciliation).

## 1. Provider Abstraction & Sandbox Mode

- **`PaymentProvider` (`app/modules/payments/providers/base.py`)**: Protocol defining `create_payment_intent`, `retrieve_payment`, `authorize_payment`, `capture_payment`, `cancel_authorization`, `verify_webhook_signature`, and `parse_webhook_event`.
- **`SandboxPaymentProvider` (`app/modules/payments/providers/sandbox.py`)**: Deterministic local sandbox adapter requiring **no live gateway connection or real credentials**. All credentials (`PAYMENT_API_KEY`, `PAYMENT_WEBHOOK_SECRET`) are loaded from environment variables via `Settings` (`app/core/config.py`), which rejects `PAYMENT_ENVIRONMENT=sandbox` in `APP_ENV=production` and rejects `PAYMENT_PROVIDER=sandbox` in `PAYMENT_ENVIRONMENT=live`.
- **Adding a Real Sandbox/Live Gateway Later:** Implement `PaymentProvider` in a new adapter module (e.g. `providers/stripe.py` or `providers/razorpay.py`) and register it in `get_payment_provider(...)` without modifying `PaymentService`, `WebhookService`, or route handlers.

## 2. PCI-Sensitive Data Handling

- No card numbers, PAN, CVV, PINs, or raw payment credentials are accepted, stored, or logged.
- `Payment.client_token` stores only a safe provider intent token for frontend SDK handoff.
- `WebhookEvent.payload_hash` stores a SHA-256 hash of the raw body alongside a sanitized non-sensitive summary (`sanitized_summary`), never unrestricted raw payloads.

## 3. Payment State Machine

```text
created -> pending
pending -> requires_action | authorized | captured | failed | cancelled
requires_action -> pending | authorized | captured | failed | cancelled
authorized -> captured | cancelled | failed
captured -> partially_refunded | refunded
partially_refunded -> refunded
```

Terminal states: `failed`, `cancelled`, `refunded`. Arbitrary status mutations from frontend or admin requests are disallowed.

## 4. Payment Intent, Authorization & Capture

1. **Intent Creation (`POST /api/v1/payments/intent`):** Authenticates customer, locks the `Order` (`SELECT FOR UPDATE`), verifies ownership, rejects `cancelled` or already-paid orders, reads `amount` and `currency` exclusively from the persisted `Order`, and creates `Payment` + `PaymentTransaction(payment_intent_created)` idempotently under `(user_id, provider, idempotency_key)`.
2. **Authorization & Capture:** `capture_payment` only captures `authorized` payments, prevents duplicate captures, validates returned `amount` and `currency`, and on `ProviderTimeoutError`/`ProviderUnavailableError` calls `retrieve_payment` to resolve uncertain outcomes before failing.
3. **Order Sync:** Successful capture updates `Order.payment_status = 'paid'` without changing `Order.status` to `delivered` or `fulfilled`.

## 5. Webhook Security, Deduplication & Reconciliation

- **Verification:** Reads raw request bytes, verifies `X-Sandbox-Signature` (`t=<unix_ts>,v1=<hmac_sha256>`) using `hmac.compare_digest`, and enforces a 300-second replay window.
- **Deduplication & Out-of-Order Protection:** Enforces `UNIQUE (provider, provider_event_id)` on `webhook_events`. Duplicate `processed`/`ignored` deliveries return `200 OK` idempotently. Capture webhooks are cross-verified via `provider.retrieve_payment(...)`. Stale failure/pending events cannot revert `captured`, `partially_refunded`, or `refunded` payments.
- **Reconciliation (`PaymentReconciliationService`):** Non-destructive admin report identifying `provider_captured_local_pending`, `local_captured_provider_failed`, duplicate `provider_payment_id`s, unprocessed webhook events, and stale pending payments. In production, schedule via Celery Beat to run periodically and alert ops.

## 6. Known Limitations

- Phase 3.5 uses the deterministic local `SandboxPaymentProvider`; no live third-party gateway SDK is connected yet.
- Refund execution belongs to Phase 3.7; Phase 3.5 prepares `refunded_amount`, `partially_refunded`/`refunded` states, and `PaymentTransactionType.REFUND`.
