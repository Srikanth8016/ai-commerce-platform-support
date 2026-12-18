# Frontend Development Guide

## Prerequisites (Ubuntu 24.04 WSL2)

- Node.js 20+ and npm (or pnpm)
- Backend running on `http://localhost:8000` (with `CORS_ORIGINS` including `http://localhost:5173`)

## Customer Web Commands

```bash
cd /mnt/c/Users/srika/ai-commerce-platform/apps/customer-web
cp -n .env.example .env
npm install
npm run typecheck
npm run test
npm run dev
```

## Coding Conventions

- Strict TypeScript (`"strict": true`, no `any`).
- Validate all forms with React Hook Form + Zod schemas matching backend Pydantic rules.
- Keep API calls inside `src/features/<feature>/api/` and server state in TanStack Query.
- Never hardcode production URLs or store refresh tokens in `localStorage`.
