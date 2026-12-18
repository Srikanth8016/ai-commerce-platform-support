# Customer Frontend Architecture (`apps/customer-web`)

## Stack
- React 19, TypeScript (strict), Vite 6, Tailwind CSS v4
- React Router v7, TanStack Query v5, Axios
- React Hook Form, Zod, Lucide React, Sonner, Radix UI primitives

## Feature-Sliced Structure
- `src/app/`: `App.tsx`, `providers.tsx` (QueryClient + AuthProvider + Toaster), `router.tsx`
- `src/components/layout/`: `AppShell` (header, search, cart/wishlist badges, skip link, footer, floating AI assistant entry) and `AccountLayout` (account sidebar navigation)
- `src/components/ui/` & `src/components/common/`: Shared UI primitives (`Button`, `Card`, `Input`, `Badge`, `Dialog`, `Skeleton`, `FormField`)
- `src/lib/`: `api-client.ts` (Axios instance, in-memory token store, refresh interceptor, `extractApiError`), `query-client.ts`, `utils.ts`
- `src/features/`:
  - `auth/` — Login, registration, forgot/reset password, route guards (`ProtectedRoute`, `GuestOnlyRoute`)
  - `categories/` — Category listing & cards
  - `products/` — Catalog search/filter/sort/pagination, product detail, rating summary
  - `cart/` — Persistent customer & guest (`X-Guest-Cart-Token`) cart, guest-to-customer merge on login
  - `wishlist/` — Authenticated wishlist queries & mutations
  - `checkout/` — Delivery address (`AddressSnapshot`), shipping method, sandbox payment intent lifecycle
  - `orders/` — Order confirmation, order history, order details, shipment tracking, cancellation, reorder
  - `returns/` & `refunds/` — Return requests, return details, linked refund status
  - `reviews/` — Product review submission, helpful/unhelpful voting, review reporting
  - `ai-assistant/` — Assistant entry points & backend-unavailable notice (pending backend AI router)
  - `profile/`, `addresses/`, `account-settings/`, `support/` — Account overview, profile editing, session management, and honest notices for unimplemented backend modules

## Query-Key Conventions
- `categoryKeys`: `["categories", ...]`
- `productKeys`: `["products", "list" | "featured" | "detail", ...]`
- `cartKeys`: `["cart", "summary" | "detail"]`
- `wishlistKeys`: `["wishlist", "default"]`
- `orderKeys`: `["orders", "list" | "detail" | "refunds", ...]`
- `returnKeys`: `["returns", "list" | "detail", ...]`

## Authentication & Error Handling
- Access and refresh JWTs are stored in memory (`InMemoryTokenStore` in `src/lib/api-client.ts`), never in `localStorage`.
- `apiClient` attaches `X-Request-ID` on every request and `Authorization: Bearer <token>` when authenticated, with single-flight 401 token refresh.
- `extractApiError` maps timeouts (`ECONNABORTED`), network errors, FastAPI `detail` strings/arrays, and HTTP 401/403/404/429/5xx statuses to safe user-facing messages.
