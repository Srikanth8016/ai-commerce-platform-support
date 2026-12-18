# Authentication & Authorization Architecture

> **Status:** Phase 2 — Implemented in `backend/app/modules/auth/` and `backend/app/modules/users/` (pending manual migration & test verification on Ubuntu).

---

## 1. Overview

The platform implements stateless short-lived **JWT Bearer access tokens** paired with stateful, **hashed opaque refresh tokens** supporting rotation, reuse detection, and immediate revocation.

- **Password Hashing:** Argon2id (`argon2-cffi`, `Type.ID`) with strength validation (minimum 10 characters, upper/lower/digit/special, common-password rejection).
- **Access Tokens:** Short-lived JWTs (`ACCESS_TOKEN_EXPIRE_MINUTES=15`) signed with `SECRET_KEY` and `JWT_ALGORITHM` (`HS256`), carrying `sub`, `jti`, `iat`, `exp`, `iss`, `aud`, `token_type="access"`, and `roles`.
- **Refresh Tokens:** Cryptographically random (`secrets.token_urlsafe(48)`), stored in `refresh_tokens` **only** as SHA-256 digests (`token_hash`) with `jti` and `family_id`.

---

## 2. Token Lifecycle & Rotation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI /api/v1/auth
    participant DB as PostgreSQL (users, refresh_tokens)
    participant R as Redis (Rate Limiter)

    C->>API: POST /login (email, password)
    API->>R: INCR auth:login_rl:{ip}:{email_hash}
    API->>DB: Verify Argon2id hash & active user
    API->>DB: Store SHA-256(refresh_token) + family_id
    API-->>C: 200 {access_token (15m), refresh_token (7d)}

    C->>API: POST /refresh (refresh_token)
    API->>DB: Lookup SHA-256(refresh_token)
    alt Token already revoked or replaced (Reuse Detected)
        API->>DB: Revoke entire family_id
        API-->>C: 401 Unauthorized
    else Token active & unexpired
        API->>DB: Insert new token in same family_id, mark old replaced_by_token_id
        API-->>C: 200 {new access_token, new refresh_token}
    end
```

---

## 3. Role-Based Access Control (RBAC)

- **Tables:** `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `refresh_tokens`.
- **Initial Roles (seeded via Alembic `0002_auth_rbac_tables`):**
  - `customer`: `profile:read`, `profile:update`
  - `support_agent`: `profile:read`, `profile:update`, `support:ticket:read`, `support:ticket:respond`
  - `admin`: all permissions including `admin:dashboard:read`, `admin:users:manage`
- **Backend Enforcement:** FastAPI dependencies (`get_current_user`, `require_authenticated_user`, `require_roles`, `require_permissions` in `app/modules/auth/dependencies.py`) enforce authorization server-side. Public `/register` always assigns `customer` and rejects extra/role fields.

---

## 4. Login Rate Limiting & Safe Logging

- `enforce_login_rate_limit` (`app/modules/auth/rate_limit.py`) tracks login attempts per client IP and SHA-256 email prefix in Redis (`AUTH_LOGIN_RATE_LIMIT_ATTEMPTS` per `AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS`).
- **Fail-open behavior:** If Redis is temporarily unavailable, a warning is logged and login proceeds rather than causing a total authentication outage.
- **Secret Protection:** Passwords, `password_hash`, raw refresh tokens, `SECRET_KEY`, and JWTs are never logged (`structlog` secret redaction + explicit field filtering).

---

## 5. Initial Admin Provisioning

Admin accounts cannot be created via public APIs. Use the idempotent CLI script from `backend/`:

```bash
./.venv/bin/python -m app.scripts.provision_admin
```

Credentials are read from `ADMIN_EMAIL`, `ADMIN_FIRST_NAME`, `ADMIN_LAST_NAME`, and `ADMIN_PASSWORD` environment variables, or prompted interactively via `getpass` if omitted.
