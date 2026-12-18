# Customer Frontend Architecture (Phase 4.1)

> **Status:** Phase 4.1 Implemented (`apps/customer-web`: design system, responsive `AppShell`, Axios client with single-flight token refresh, `AuthProvider`, React Router guards, Auth & Profile pages, Vitest suite).

## 1. Feature-Based Structure

- `src/app/`: `App.tsx`, `providers.tsx` (TanStack Query + `AuthProvider` + Sonner `Toaster`), `router.tsx`.
- `src/components/`: `ui/` primitives (`Button`, `Input`, `Label`, `Card`, `Badge`, `Dialog`, `Skeleton`), `common/form-field.tsx`, `feedback/states.tsx`, `layout/app-shell.tsx`.
- `src/features/auth/`: `api/`, `components/route-guards.tsx`, `hooks/use-auth.tsx`, `schemas/auth.schemas.ts`, `types/`, `pages/` (`HomePage`, `LoginPage`, `RegisterPage`, `ForgotPasswordPage`, `ResetPasswordPage`).
- `src/features/profile/`: `pages/` (`AccountPage`, `ProfilePage`).
- `src/lib/`: `api-client.ts`, `query-client.ts`, `utils.ts`.

## 2. Authentication Lifecycle & Token Security

- **Actual Backend Contract:** `POST /api/v1/auth/login` and `POST /api/v1/auth/refresh` return `{ access_token, refresh_token, token_type, expires_in }` in JSON (not `HttpOnly` cookies).
- **In-Memory Token Store:** `tokenStore` in `src/lib/api-client.ts` holds `access_token` and `refresh_token` strictly in memory for the active tab. Refresh tokens are **never** written to `localStorage`.
- **Single-Flight Refresh:** Concurrent `401` responses share one in-flight `POST /auth/refresh` promise (`refreshPromise`), preventing duplicate refresh calls and infinite loops on `/auth/login`, `/auth/register`, `/auth/refresh`, and `/auth/logout`.

## 3. Known Backend Dependencies

- `/forgot-password` and `/reset-password` provide full UI & Zod validation, but backend `/auth/forgot-password` and `/auth/reset-password` endpoints are not yet implemented; the UI displays an explicit pending-integration notice instead of faking success.
- Product catalog, cart, and order history UIs follow in Phases 4.2+.
