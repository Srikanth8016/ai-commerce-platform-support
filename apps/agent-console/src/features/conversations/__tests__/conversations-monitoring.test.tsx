import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as conversationsApi from "@/features/conversations/api/conversations-api";
import type {
  AiConversationDetail,
  AiConversationSummary,
} from "@/features/conversations/types/conversation.types";
import * as statusApi from "@/features/dashboard/api/console-status-api";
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

function makeSummaries(count: number): AiConversationSummary[] {
  return Array.from({ length: count }, (_, idx) => ({
    conversation_id: `conv-${idx + 1}`,
    title: `Order inquiry #${idx + 1}`,
    updated_at: `2026-12-${String(17 - (idx % 10)).padStart(2, "0")}T10:00:00Z`,
    message_count: idx + 2,
  }));
}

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

describe("Agent Conversation Monitoring & Timeline (Phase 6.2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    vi.mocked(statusApi.getHealthRequest).mockResolvedValue({ status: "ok" });
    vi.mocked(statusApi.getReadinessRequest).mockResolvedValue({
      status: "ready",
      checks: { database: "ok", redis: "ok" },
    });
    vi.mocked(statusApi.getAiStatusRequest).mockResolvedValue({
      available: true,
      model: "llama-3.3-70b-versatile",
    });
  });

  it("renders dashboard KPIs, search, filters, and pagination on /conversations", async () => {
    const user = userEvent.setup();
    vi.mocked(conversationsApi.listOwnConversationsRequest).mockResolvedValue(
      makeSummaries(12),
    );

    renderRoute("/conversations");

    expect(
      await screen.findByRole("heading", { name: /ai conversations/i }),
    ).toBeInTheDocument();
    const kpiSection = screen.getByRole("region", {
      name: /conversation monitoring metrics/i,
    });
    expect(await within(kpiSection).findByText("12")).toBeInTheDocument();
    expect(screen.getAllByText("Unavailable").length).toBeGreaterThanOrEqual(4);

    // Page 1 shows 10 items, Next moves to page 2
    expect(screen.getByText(/page 1 of 2/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(screen.getByText(/page 2 of 2/i)).toBeInTheDocument();

    // Search filters list and shows empty state when no match
    await user.type(screen.getByLabelText(/search conversations/i), "conv-12");
    expect(await screen.findByText("Order inquiry #12")).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/search conversations/i));
    await user.type(screen.getByLabelText(/search conversations/i), "no-such-id");
    expect(screen.getByText(/no matching conversations/i)).toBeInTheDocument();

    await user.click(
      screen.getAllByRole("button", { name: /clear filters/i })[0],
    );
    expect(screen.getByText(/page 1 of 2/i)).toBeInTheDocument();
  });

  it("handles empty and error states with retry on /conversations", async () => {
    const user = userEvent.setup();
    vi.mocked(conversationsApi.listOwnConversationsRequest)
      .mockRejectedValueOnce(new Error("Network failure"))
      .mockResolvedValueOnce([]);

    renderRoute("/conversations");

    expect(
      await screen.findByText(/unable to load conversations/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByText(/no ai conversations recorded for this account/i),
    ).toBeInTheDocument();
  });

  it("renders conversation detail, message timeline, activity, handoffs, and escalation", async () => {
    const user = userEvent.setup();
    const detail: AiConversationDetail = {
      conversation_id: "conv-99",
      title: "Refund & Shipment Inquiry",
      customer_reference: "cust-42",
      status: "escalated",
      assigned_agent: "Support Agent",
      outcome: "Escalated to Tier-2",
      messages: [
        {
          id: "m1",
          role: "user",
          content: "Where is my order #1004?",
          created_at: "2026-12-17T09:00:00Z",
        },
        {
          id: "m2",
          role: "assistant",
          content: "Let me check your shipment status.",
          created_at: "2026-12-17T09:01:00Z",
          agent_name: "Order Agent",
        },
      ],
      events: [
        {
          id: "e1",
          event_type: "agent_started",
          agent_name: "Supervisor Agent",
          timestamp: "2026-12-17T09:00:05Z",
          summary: "Routed customer inquiry to Order Agent.",
        },
      ],
      handoffs: [
        {
          id: "h1",
          previous_agent: "Supervisor Agent",
          next_agent: "Order Agent",
          reason: "Order tracking intent detected",
          timestamp: "2026-12-17T09:00:06Z",
          result: "Accepted",
        },
      ],
      human_intervention: {
        id: "hi-1",
        reason: "Customer requested manual refund override",
        requested_team: "Support Supervisors",
        status: "Pending",
        assigned_human_agent: null,
        resolution_details: null,
        requested_at: "2026-12-17T09:02:00Z",
      },
    };

    vi.mocked(conversationsApi.getOwnConversationDetailRequest).mockResolvedValue(
      detail,
    );

    renderRoute("/conversations/conv-99");

    expect(
      await screen.findByText(/refund & shipment inquiry/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/where is my order #1004\?/i)).toBeInTheDocument();
    expect(screen.getByText(/let me check your shipment status\./i)).toBeInTheDocument();
    expect(screen.getByText(/routed customer inquiry to order agent\./i)).toBeInTheDocument();
    expect(screen.getByText(/order tracking intent detected/i)).toBeInTheDocument();
    expect(
      screen.getByText(/customer requested manual refund override/i),
    ).toBeInTheDocument();

    // Verify no approval/mutation buttons are rendered in Phase 6.2
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();

    // Message search filters timeline
    await user.type(screen.getByLabelText(/search conversation messages/i), "#1004");
    expect(screen.getByText(/where is my order #1004\?/i)).toBeInTheDocument();
    expect(
      screen.queryByText(/let me check your shipment status\./i),
    ).not.toBeInTheDocument();

    // Empty telemetry states when backend omits optional fields
    cleanup();
    vi.mocked(conversationsApi.getOwnConversationDetailRequest).mockResolvedValue({
      conversation_id: "conv-basic",
      title: "Basic Chat",
      messages: [],
    });
    renderRoute("/conversations/conv-basic");
    expect(
      await screen.findByText(/no orchestration events returned by the backend/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/no agent handoff transitions recorded/i),
    ).toBeInTheDocument();
  });

  it("enforces RBAC and blocks non-console customer accounts", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/conversations");

    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
