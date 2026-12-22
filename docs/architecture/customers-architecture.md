# Customers Module Architecture (Phase 9.1.1)

> **Status:** Phase 9.1.1 Implemented (`backend/app/modules/customers/`).

## 1. Purpose & Module Boundaries

The `customers` module provides administrative visibility and lifecycle management over platform user and customer accounts without duplicating `User`, `Role`, `Permission`, or `RefreshToken` models.

- **Reused Models:** `User`, `Role`, `UserRole`, `UserAccountStatusHistory` (`app.modules.users.models`), `RefreshToken` (`app.modules.auth.models`), `Order` (`app.modules.orders.models`), `SupportTicket` (`app.modules.support.models`).
- **Shared Directory Service:** `CustomerDirectoryService` (`app.modules.customers.service`) powers both `/api/v1/admin/customers` and the compatibility endpoint `/api/v1/admin/users`.

## 2. Query & N+1 Prevention Strategy

- Role associations are eager-loaded via `selectinload(User.user_roles).selectinload(UserRole.role)`.
- Role filtering uses `User.user_roles.any(UserRole.role.has(Role.name == ...))` (`EXISTS` subquery) to avoid row multiplication during `LIMIT/OFFSET` pagination.
- Directory order counts and support ticket counts are batch-aggregated in two `GROUP BY user_id` queries rather than per-row queries.

## 3. Account Lifecycle & Security Guardrails

```text
active  ──(suspend)──▶ suspended ──(reactivate)──▶ active
  │                        │
  └──(deactivate)──────────┴──(deactivate)──▶ deactivated (terminal, PII anonymized)
```

- **RBAC:** All endpoints require `admin:users:manage` (`PermissionName.ADMIN_USERS_MANAGE`).
- **Last Active Administrator Protection:** Suspending or deactivating an active `admin` is blocked with `409 Conflict` when `count_active_admins() <= 1`.
- **Session Revocation:** Suspending or deactivating an account atomically revokes all active `RefreshToken` rows for the user.
- **Audit Trail:** Every transition updates `account_status`, `status_reason`, `status_changed_at`, `status_changed_by`, appends to `user_account_status_history`, and emits a structured `structlog` event.
- **Sensitive Data Exclusion:** `password_hash` and `refresh_tokens` are never serialized in directory or detail DTOs.
