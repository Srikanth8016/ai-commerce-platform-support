# Customer Frontend Testing Guide (`apps/customer-web`)

## Unit & Integration Tests (Vitest + React Testing Library)
Run all unit and component integration tests from `apps/customer-web`:

```powershell
npm test
```

Watch mode during development:

```powershell
npm run test:watch
```

### Test Coverage by Feature
- `src/lib/__tests__/api-client-errors.test.ts` — Timeout, network, validation, 401/403/404/429/5xx error extraction
- `src/features/auth/__tests__/auth-and-routing.test.tsx` — Home, mobile nav, protected/guest routes, login, registration, logout
- `src/features/home/__tests__/home-page.test.tsx` — Hero, categories, featured products, empty & error/retry states
- `src/features/products/__tests__/product-catalog-and-detail.test.tsx` — Search debounce, filters, sort, pagination, product details, 404
- `src/features/cart/__tests__/cart-page.test.tsx` — Cart loading, empty state, quantity bounds, remove, error/retry, checkout navigation
- `src/features/wishlist/__tests__/wishlist-page.test.tsx` — Auth guard, loading, add-to-cart, remove, error/retry
- `src/features/checkout/__tests__/checkout-and-order.test.tsx` — Address validation, duplicate-submit guard, sandbox payment, pay-later, 409 stock error, 404
- `src/features/orders/__tests__/orders-and-tracking.test.tsx` — Order history, pagination, status filter, cancellation, reorder, tracking timeline, 403/404
- `src/features/returns/__tests__/returns-and-refunds.test.tsx` — Return history, form validation, return creation, 409 error, refund status
- `src/features/reviews/__tests__/product-reviews.test.tsx` — Review list, submission validation, pending moderation, voting, reporting
- `src/features/ai-assistant/__tests__/assistant-page.test.tsx` — Auth guard, entry points, backend-unavailable state, context links
- `src/features/profile/__tests__/account-hub.test.tsx` — Account sidebar, profile update, address book, settings/logout-all, support tickets

## End-to-End Tests (Playwright)
`@playwright/test` and `playwright.config.ts` are not currently installed or configured in `apps/customer-web`. Add `@playwright/test` and a dedicated test environment before running browser E2E suites.
