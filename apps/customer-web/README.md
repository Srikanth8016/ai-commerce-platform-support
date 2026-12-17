# AI Commerce — Customer Web (`apps/customer-web`)

React 19 + TypeScript + Vite + Tailwind CSS v4 + TanStack Query storefront foundation.

## Quick Start (Ubuntu 24.04)

```bash
cd /mnt/c/Users/srika/ai-commerce-platform/apps/customer-web
cp -n .env.example .env
npm install
npm run dev
```

## Scripts

- `npm run dev` — start Vite dev server on `http://localhost:5173`
- `npm run build` — run TypeScript check and production Vite bundle
- `npm run typecheck` — run strict `tsc --noEmit`
- `npm run test` — run Vitest + React Testing Library suite

## Environment Variables

- `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`)
- `VITE_CUSTOMER_APP_NAME` (default `AI Commerce Store`)

Never place backend secrets in `VITE_*` variables.
