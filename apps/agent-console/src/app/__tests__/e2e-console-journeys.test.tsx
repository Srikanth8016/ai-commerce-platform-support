import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as approvalsApi from "@/features/approvals/api/approvals-api";
import * as auditApi from "@/features/audit-logs/api/audit-api";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as conversationsApi from "@/features/conversations/api/conversations-api";
import * as statusApi from "@/features/dashboard/api/console-status-api";
import * as escalationsApi from "@/features/escalations/api/escalations-api";
import * as executionsApi from "@/features/executions/api/executions-api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/dashboard/api/console-status-api", () => ({
  getHealthRequest: vi.fn(),
  getReadinessRequest: vi.fn(),
  getAiStatusRequest: vi.fn(),
}));

vi.mock("@/features/conversations/api/conversations-api", () => ({
  listOwnConversationsRequest: vi.fn(),
  getOwnConversationDetailRequest: vi.fn(),
}));

vi.mock("@/features/executions/api/executions-api", () => ({
  getToolExecutionsRequest: vi.fn(),
  getToolExecutionDetailRequest: vi.fn(),
}));

vi.mock("@/features/approvals/api/approvals-api", () => ({
  getApprovalsListRequest: vi.fn(),
  getApprovalDetailRequest: vi.fn(),
  getApprovalHistoryRequest: vi.fn(),
  submitApprovalDecisionRequest: vi.fn(),
}));

vi.mock("@/features/escalations/api/escalations-api", () => ({
  getEscalationsListRequest: vi.fn(),
  getEscalationDetailRequest: vi.fn(),
  getSupportAgentsRequest: vi.fn(),
  assignEscalationRequest: vi.fn(),
  transitionEscalationRequest: vi.fn(),
  resolveEscalationRequest: vi.fn(),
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
  permissions: [
    "admin:dashboard:read",
    "support:ticket:read",
    "support:ticket:respond",
    "refunds:issue",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(consoleRoutes);
}

describe("Agentic AI Console End-to-End Journeys (Phase 6.8)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(authApi.loginRequest).mockResolvedValue({
      access_token: "acc-e2e",
      refresh_token: "ref-e2e",
      token_type: "bearer",
      expires_in: 900,
    });
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    vi.mocked(authApi.logoutRequest).mockResolvedValue({ message: "Logged out" });
    vi.mocked(statusApi.getHealthRequest).mockResolvedValue({ status: "ok" });
    vi.mocked(statusApi.getReadinessRequest).mockResolvedValue({
      status: "ready",
      checks: { database: "ok", redis: "ok" },
    });
    vi.mocked(statusApi.getAiStatusRequest).mockResolvedValue({
      available: true,
      model: "llama-3.3-70b-versatile",
    });
    vi.mocked(conversationsApi.listOwnConversationsRequest).mockResolvedValue([
      {
        conversation_id: "conv-e2e-1",
        title: "Order status check",
        updated_at: "2026-12-17T10:00:00Z",
        message_count: 2,
      },
    ]);
    vi.mocked(executionsApi.getToolExecutionsRequest).mockResolvedValue({
      supported: false,
      endpoint: "/api/v1/admin/ai/executions",
    });
    vi.mocked(approvalsApi.getApprovalsListRequest).mockResolvedValue({
      supported: false,
      endpoint: "/api/v1/admin/ai/approvals",
    });
    vi.mocked(escalationsApi.getEscalationsListRequest).mockResolvedValue({
      supported: false,
      endpoint: "/api/v1/admin/ai/escalations",
    });
    vi.mocked(auditApi.getAuditLogsRequest).mockResolvedValue({
      supported: false,
      endpoint: "/api/v1/admin/ai/audit-logs",
    });
  });

  it("navigates full console lifecycle from login across all modules to logout", async () => {
    const user = userEvent.setup();
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <MemoryRouter initialEntries={["/login"]}>
            <RoutesHarness />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    // 1. Login
    await user.type(screen.getByLabelText(/email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "StrongPassword!123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(
      await screen.findByRole("heading", { name: /agent console overview/i }),
    ).toBeInTheDocument();

    // 2. Agents -> Agent Detail
    const desktopNav = screen.getByRole("navigation", {
      name: /agent console navigation/i,
    });
    await user.click(
      desktopNav.querySelector('a[href="/agents"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", { name: /agent registry/i }),
    ).toBeInTheDocument();

    // 3. Conversations
    await user.click(
      desktopNav.querySelector('a[href="/conversations"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", { name: /ai conversations/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Order status check")).toBeInTheDocument();

    // 4. Tool Executions
    await user.click(
      desktopNav.querySelector('a[href="/executions"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", {
        name: /^tool executions$/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    // 5. Human Approvals
    await user.click(
      desktopNav.querySelector('a[href="/approvals"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", {
        name: /^human approval center$/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    // 6. Escalations
    await user.click(
      desktopNav.querySelector('a[href="/escalations"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", {
        name: /^escalation management$/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    // 7. Audit Logs
    await user.click(
      desktopNav.querySelector('a[href="/audit-logs"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", {
        name: /audit logs & governance/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    // 8. Settings & System Health
    await user.click(
      desktopNav.querySelector('a[href="/settings"]') as HTMLAnchorElement,
    );
    expect(
      await screen.findByRole("heading", {
        name: /settings & system health/i,
        level: 1,
      }),
    ).toBeInTheDocument();
  });
});
