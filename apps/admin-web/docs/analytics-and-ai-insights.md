# Admin Analytics & AI Insights (`apps/admin-web`)

## Page Structure
- `/analytics` ([analytics-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/admin-web/src/features/analytics/pages/analytics-page.tsx)): Executive KPI cards, distribution charts (Orders by Status, Shipments by Status, Reviews Moderation), aggregate CSV export, and documented backend gaps.
- `/ai-insights` ([ai-insights-page.tsx](file:///c:/Users/srika/ai-commerce-platform/apps/admin-web/src/features/analytics/pages/ai-insights-page.tsx)): Displays backend LLM status (`GET /api/v1/ai/status`) and an honest unavailable state for admin AI insights.

## Backend API Dependencies
- `GET /api/v1/admin/orders/summary` (`orders:read`)
- `GET /api/v1/inventory/summary` (`inventory:read`)
- `GET /api/v1/admin/shipments/summary` (`shipping:read`)
- `GET /api/v1/admin/reviews/summary` (`reviews:read`)
- `GET /api/v1/admin/returns?limit=1&offset=0` (`returns:read`)
- `GET /api/v1/admin/refunds?limit=1&offset=0` (`refunds:read`)
- `GET /api/v1/ai/status`

## CSV Export Behaviour
- Exports **only** non-PII aggregate summary metrics currently authorized and loaded for the signed-in administrator (`admin-analytics-summary.csv`).

## Known Backend Gaps
- No date-range filtering or period-over-period comparisons on summary endpoints.
- No time-series sales/revenue endpoints.
- No product/category sales performance endpoints.
- No customer registration/retention cohort endpoints.
- No support ticket analytics endpoints.
- No admin AI insights / anomaly-detection endpoints.
