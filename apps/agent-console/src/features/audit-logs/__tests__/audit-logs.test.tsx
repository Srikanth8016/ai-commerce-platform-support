import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as auditApi from "@/features/audit-logs/api/audit-api";
import type {
  AuditEventDetail,
  AuditListResponse,
} from "@/features/audit-logs/types/audit.types";
import { buildAuditLogsCsv } from "@/features/audit-logs/utils/export-audit-csv";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/audit-logs/api/audit-api", () => ({
  getAuditLogsRequest: vi.fn(),
  getAuditEventDetailRequest: vi.fn(),
}));

const adminUser: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: ["admin:dashboard:read", "support:ticket:read"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const customerUser: UserProfile = {
  ...adminUser,
  id: "cust-1",
  email: "customer@example.com",
  roles: ["customer"],
  permissions: ["profile:read"],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(consoleRoutes);
}

function renderRoute(initialPath: string): void {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <RoutesHarness />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Agent Audit Logs & Governance (Phase 6.6)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
  });

  it("escapes CSV cells and neutralizes formula injection", () => {
    const csv = buildAuditLogsCsv([
      {
        event_id: "evt-1",
        event_type: "tool.failed",
        actor_type: "agent",
        actor_id: "=cmd|'/C calc'!A0",
        agent_name: "Order Agent",
        action: 'cancel "order"',
        target_resource: "orders/123",
        result: "failed",
        timestamp: "2026-12-17T10:00:00Z",
        correlation_id: "corr-1",
        conversation_id: null,
        execution_id: null,
        approval_id: null,
        escalation_id: null,
      },
    ]);

    expect(csv).toContain("\"'=cmd|'/C calc'!A0\"");
    expect(csv).toContain('"cancel ""order"""');
  });

  it("renders audit overview, governance views, filters, pagination, and read-only explorer", async () => {
    const user = userEvent.setup();
    const listResp: AuditListResponse = {
      items: [
        {
          event_id: "evt-401",
          event_type: "approval.decision",
          actor_type: "human",
          actor_id: "admin-1",
          agent_name: "Refund Agent",
          action: "approve_refund",
          target_resource: "orders/ORD-401",
          result: "approved",
          timestamp: "2026-12-17T10:00:00Z",
          correlation_id: "corr-401",
          conversation_id: "conv-401",
          execution_id: "exec-401",
          approval_id: "apr-401",
          escalation_id: "esc-401",
        },
      ],
      total: 14,
      page: 1,
      page_size: 10,
      overview: {
        total: 14,
        agent_initiated: 8,
        human_initiated: 6,
        tool_executions: 5,
        approval_decisions: 3,
        escalations: 2,
        failed_or_denied: 1,
        security_events: 1,
      },
    };

    vi.mocked(auditApi.getAuditLogsRequest).mockResolvedValue({
      supported: true,
      data: listResp,
    });

    renderRoute("/audit-logs");

    expect(
      await screen.findByRole("heading", {
        name: /audit logs & governance/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    const kpiSection = screen.getByRole("region", {
      name: /audit overview metrics/i,
    });
    expect(await within(kpiSection).findByText("14")).toBeInTheDocument();
    expect(
      within(screen.getByRole("table")).getByText("Approved (Not Executed)"),
    ).toBeInTheDocument();

    // Read-only: no edit or delete buttons
    expect(screen.queryByRole("button", { name: /edit/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete/i })).not.toBeInTheDocument();

    // Governance view tab
    await user.click(screen.getByRole("tab", { name: /denied by auth/i }));
    expect(auditApi.getAuditLogsRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ governance_view: "denied", page: 1 }),
    );

    // Pagination
    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(auditApi.getAuditLogsRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2 }),
    );
  });

  it("handles error/retry, backend-unavailable, and empty states on /audit-logs", async () => {
    const user = userEvent.setup();
    vi.mocked(auditApi.getAuditLogsRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce({
        supported: false,
        endpoint: "/api/v1/admin/ai/audit-logs",
      })
      .mockResolvedValueOnce({
        supported: true,
        data: { items: [], total: 0, page: 1, page_size: 10 },
      });

    renderRoute("/audit-logs");

    expect(
      await screen.findByText(/unable to load audit logs/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByText(/audit log endpoint is not yet exposed/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /refresh/i }));
    expect(
      await screen.findByText(/no matching audit events/i),
    ).toBeInTheDocument();
  });

  it("renders audit event detail with masked metadata and related-record links", async () => {
    const detail: AuditEventDetail = {
      event_id: "evt-500",
      event_type: "tool.authorization_denied",
      actor_type: "agent",
      actor_id: "Refund Agent",
      agent_name: "Refund Agent",
      action: "issue_refund",
      target_resource: "orders/ORD-500",
      result: "denied",
      timestamp: "2026-12-17T12:00:00Z",
      correlation_id: "corr-500",
      conversation_id: "conv-500",
      execution_id: "exec-500",
      approval_id: "apr-500",
      escalation_id: "esc-500",
      support_ticket_id: "tkt-500",
      retention_policy: "90 days",
      metadata: {
        api_key: "gsk_secret_12345678",
        policy: "requires_human_approval",
      },
    };

    vi.mocked(auditApi.getAuditEventDetailRequest).mockResolvedValue({
      supported: true,
      data: detail,
    });

    renderRoute("/audit-logs/evt-500");

    expect(await screen.findByText("tool.authorization_denied")).toBeInTheDocument();
    expect(screen.queryByText(/gsk_secret_12345678/)).not.toBeInTheDocument();
    expect(screen.getByText(/\[REDACTED\]/)).toBeInTheDocument();

    expect(
      screen.getByRole("link", { name: /related conversation/i }),
    ).toHaveAttribute("href", "/conversations/conv-500");
    expect(
      screen.getByRole("link", { name: /related execution/i }),
    ).toHaveAttribute("href", "/executions/exec-500");
    expect(
      screen.getByRole("link", { name: /related approval/i }),
    ).toHaveAttribute("href", "/approvals/apr-500");
    expect(
      screen.getByRole("link", { name: /related escalation/i }),
    ).toHaveAttribute("href", "/escalations/esc-500");
  });

  it("enforces RBAC and blocks customer accounts on /audit-logs", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/audit-logs");

    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
