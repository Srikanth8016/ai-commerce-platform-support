# Authentication API Reference (`/api/v1/auth`)

All endpoints are mounted under `/api/v1/auth` and documented interactively in Swagger UI (`/api/docs`) using `HTTPBearer` authentication (`Authorization: Bearer <access_token>`).

---

## Endpoints

| Method | Path | Auth Required | Role / Permission | Description |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | No | Public | Register a new `customer` account (`201 Created`) |
| `POST` | `/api/v1/auth/login` | No | Public (Rate-Limited) | Authenticate with email/password -> `TokenPairResponse` (`200 OK`) |
| `POST` | `/api/v1/auth/refresh` | No | Refresh Token | Rotate refresh token and issue new `TokenPairResponse` (`200 OK`) |
| `POST` | `/api/v1/auth/logout` | No | Refresh Token | Revoke supplied refresh token (`200 OK`) |
| `POST` | `/api/v1/auth/logout-all` | Yes | Authenticated | Revoke all active refresh tokens for current user (`200 OK`) |
| `GET` | `/api/v1/auth/me` | Yes | Authenticated | Return `UserProfileResponse` (`200 OK`) |
| `PATCH` | `/api/v1/auth/me` | Yes | Authenticated | Update permitted profile fields (`first_name`, `last_name`, `phone_number`) |
| `GET` | `/api/v1/auth/admin/test` | Yes | `admin` | Verify admin RBAC access (`200 OK` / `403 Forbidden`) |
| `GET` | `/api/v1/auth/support/test` | Yes | `support_agent` | Verify support-agent RBAC access (`200 OK` / `403 Forbidden`) |

---

## Standard Error Responses

All errors use the centralized JSON error envelope with `request_id`:

```json
{
  "error": {
    "code": "unauthorized",
    "message": "Invalid or expired access token."
  },
  "request_id": "a4c1d2e3-..."
}
```

- `401 Unauthorized` — Missing, malformed, expired, or revoked credentials.
- `403 Forbidden` — Authenticated user lacks the required role or permission.
- `409 Conflict` — Duplicate email during registration.
- `422 Unprocessable Entity` — Pydantic validation or password strength policy failure.
- `429 Too Many Requests` — Login rate limit exceeded.
