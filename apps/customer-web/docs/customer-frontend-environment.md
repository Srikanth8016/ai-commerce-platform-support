# Customer Frontend Environment Guide (`apps/customer-web`)

## Required & Supported Environment Variables
Defined in `.env.example` (never commit secrets to `VITE_*` variables, as Vite bundles them into client-side assets):

| Variable | Example Value | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8001/api/v1` | Base URL for the FastAPI backend API v1 |
| `VITE_CUSTOMER_APP_NAME` | `AI Commerce Store` | Storefront display name in header, footer, and page chrome |

## Local Setup
1. Copy `.env.example` to `.env` inside `apps/customer-web`.
2. Ensure `VITE_API_BASE_URL` matches the running FastAPI backend port (`BACKEND_PORT` in the root `.env`).
3. Ensure `CORS_ORIGINS` in the backend `.env` includes `http://localhost:5173`.
4. Start the dev server from `apps/customer-web`:

```powershell
npm run dev
```

## Quality & Build Verification Commands
```powershell
npm run typecheck
npm run lint
npm test
npm run build
```
