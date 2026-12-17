# Admin Support Ticket Management (`apps/admin-web`)

## Module Structure
```
src/features/support/
├── pages/
│   ├── support-tickets-page.tsx        # /support
│   └── support-ticket-detail-page.tsx  # /support/:ticketId
└── __tests__/
    └── support-tickets.test.tsx
```

## Permissions
- `support:ticket:read` — Required to view `/support` and `/support/:ticketId` and see Support Tickets in the sidebar.
- `support:ticket:respond` — Required for replying to customers, adding internal notes, updating status/priority, assigning agents, and escalating tickets once backend endpoints are implemented.

## Backend API Dependencies & Known Gaps
As of Phase 5.8, `backend/app/api/v1/router.py` does **not** expose a support ticket router. The following endpoints are documented as required before live queue, conversation, assignment, and escalation features can be enabled:
- `GET /api/v1/admin/support/tickets/summary`
- `GET /api/v1/admin/support/tickets` (paginated queue with search, status, priority, category, assigned agent)
- `GET /api/v1/admin/support/tickets/{ticket_id}` (ticket details, conversation history, attachments, timeline)
- `POST /api/v1/admin/support/tickets/{ticket_id}/messages` (customer replies & internal staff notes)
- `PATCH /api/v1/admin/support/tickets/{ticket_id}` (status, priority, assignment)
- `POST /api/v1/admin/support/tickets/{ticket_id}/escalate`
- `GET /api/v1/admin/users?role=support_agent` (available support agents)
