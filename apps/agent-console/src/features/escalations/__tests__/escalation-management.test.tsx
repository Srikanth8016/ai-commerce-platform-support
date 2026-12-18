import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as escalationsApi from "@/features/escalations/api/escalations-api";
import type {
  EscalationDetail,
  EscalationListResponse,
} from "@/features/escalations/types/escalation.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/escalations/api/escalations-api", () => ({
  getEscalationsListRequest: vi.fn(),
  getEscalationDetailRequest: vi.fn(),
  getSupportAgentsRequest: vi.fn(),
  assignEscalationRequest: vi.fn(),
  transitionEscalationRequest: vi.fn(),
  resolveEscalationRequest: vi.fn(),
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
  permissions: ["admin:dashboard:read", "support:ticket:read", "support:ticket:respond"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const readOnlySupervisor: UserProfile = {
  ...adminUser,
  id: "sup-ro",
  email: "readonly@example.com",
  roles: ["support_agent"],
  permissions: ["support:ticket:read"],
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

function makeEscalationDetail(
  overrides: Partial<EscalationDetail> = {},
): EscalationDetail {
  return {
    escalation_id: "esc-301",
    conversation_id: "conv-301",
    customer_reference: "cust-301",
    triggering_agent: "Support Agent",
    reason: "Customer requested manual warranty override",
    priority: "critical",
    status: "open",
    assigned_agent_id: null,
    assigned_agent_name: null,
    created_at: "2026-12-17T08:00:00Z",
    updated_at: "2026-12-17T08:05:00Z",
    order_id: "ord-301",
    order_number: "ORD-3010",
    customer_issue: "Device stopped charging within 14 days.",
    ai_summary: "AI detected warranty claim outside automated threshold.",
    relevant_messages: [
      {
        id: "msg-1",
        speaker: "Customer",
        content: "Please escalate this to a supervisor.",
        created_at: "2026-12-17T08:04:00Z",
      },
    ],
    execution_ids: ["exec-301"],
    approval_ids: ["apr-301"],
    support_ticket_id: "tkt-301",
    timeline: [
      {
        id: "ev-1",
        event_type: "escalation_created",
        timestamp: "2026-12-17T08:05:00Z",
        actor_name: "Support Agent",
        details: "Escalated due to manual warranty override.",
      },
    ],
    assignment_history: [],
    allowed_transitions: ["accept_handoff", "reopen"],
    resolution_category: null,
    resolution_summary: null,
    resolution_notes: null,
    resolved_at: null,
    resolved_by: null,
    ...overrides,
  };
}

describe("Escalation Management & Supervisor Workflows (Phase 6.5)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    vi.mocked(escalationsApi.getSupportAgentsRequest).mockResolvedValue({
      supported: true,
      data: [
        {
          id: "agent-1",
          name: "Alex Rivera",
          email: "alex@example.com",
          active_escalations_count: 2,
        },
      ],
    });
  });

  it("renders escalation overview, supervisor view tabs, filters, and pagination", async () => {
    const user = userEvent.setup();
    const listResp: EscalationListResponse = {
      items: [makeEscalationDetail()],
      total: 12,
      page: 1,
      page_size: 10,
      overview: {
        total: 12,
        open: 4,
        assigned: 3,
        unassigned: 4,
        in_progress: 2,
        resolved: 3,
        critical: 2,
        average_resolution_minutes: 18.5,
        agent_workload: [
          {
            id: "agent-1",
            name: "Alex Rivera",
            email: "alex@example.com",
            active_escalations_count: 2,
          },
        ],
      },
    };

    vi.mocked(escalationsApi.getEscalationsListRequest).mockResolvedValue({
      supported: true,
      data: listResp,
    });

    renderRoute("/escalations");

    expect(
      await screen.findByRole("heading", {
        name: /^escalation management$/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    const kpiSection = screen.getByRole("region", {
      name: /escalation overview metrics/i,
    });
    expect(await within(kpiSection).findByText("12")).toBeInTheDocument();
    expect(within(kpiSection).getByText("18.5 min")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /^unassigned$/i }));
    expect(escalationsApi.getEscalationsListRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ view: "unassigned", page: 1 }),
    );

    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(escalationsApi.getEscalationsListRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2 }),
    );
  });

  it("handles error/retry, backend-unavailable, and empty states on /escalations", async () => {
    const user = userEvent.setup();
    vi.mocked(escalationsApi.getEscalationsListRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce({
        supported: false,
        endpoint: "/api/v1/admin/ai/escalations",
      })
      .mockResolvedValueOnce({
        supported: true,
        data: { items: [], total: 0, page: 1, page_size: 10 },
      });

    renderRoute("/escalations");

    expect(
      await screen.findByText(/unable to load escalations/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByText(/escalation management endpoint is not yet exposed/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /refresh/i }));
    expect(
      await screen.findByText(/no matching escalations/i),
    ).toBeInTheDocument();
  });

  it("supports assignment, handoff transition, resolution, and cross-module links", async () => {
    const user = userEvent.setup();
    const detail = makeEscalationDetail();

    vi.mocked(escalationsApi.getEscalationDetailRequest).mockResolvedValue({
      supported: true,
      data: detail,
    });
    vi.mocked(escalationsApi.assignEscalationRequest).mockResolvedValue(
      makeEscalationDetail({
        assigned_agent_id: "agent-1",
        assigned_agent_name: "Alex Rivera",
        status: "assigned",
      }),
    );
    vi.mocked(escalationsApi.transitionEscalationRequest).mockResolvedValue(
      makeEscalationDetail({ status: "in_progress" }),
    );
    vi.mocked(escalationsApi.resolveEscalationRequest).mockResolvedValue(
      makeEscalationDetail({ status: "resolved" }),
    );

    renderRoute("/escalations/esc-301");

    expect(
      await screen.findByText(/customer requested manual warranty override/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/ai detected warranty claim outside automated threshold/i),
    ).toBeInTheDocument();

    // Cross-module links
    expect(
      screen.getByRole("link", { name: /view conversation/i }),
    ).toHaveAttribute("href", "/conversations/conv-301");
    expect(
      screen.getByRole("link", { name: /execution exec-301/i }),
    ).toHaveAttribute("href", "/executions/exec-301");
    expect(
      screen.getByRole("link", { name: /approval apr-301/i }),
    ).toHaveAttribute("href", "/approvals/apr-301");

    // Assign human agent
    await screen.findByRole("option", { name: /alex rivera/i });
    await user.selectOptions(
      screen.getByLabelText(/assign human support agent/i),
      "agent-1",
    );
    await user.click(screen.getByRole("button", { name: /assign agent/i }));
    expect(escalationsApi.assignEscalationRequest).toHaveBeenCalledWith(
      "esc-301",
      { agent_id: "agent-1" },
    );

    // Handoff transition
    await user.click(screen.getByRole("button", { name: /accept handoff/i }));
    expect(escalationsApi.transitionEscalationRequest).toHaveBeenCalledWith(
      "esc-301",
      { action: "accept_handoff" },
    );

    // Resolution validation & submission
    await user.click(screen.getByRole("button", { name: /record resolution/i }));
    expect(
      await screen.findByText(
        /resolution category and resolution summary are required/i,
      ),
    ).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/resolution category/i),
      "warranty_approved",
    );
    await user.type(
      screen.getByLabelText(/resolution summary/i),
      "Issued replacement order.",
    );
    await user.click(screen.getByRole("button", { name: /record resolution/i }));
    expect(escalationsApi.resolveEscalationRequest).toHaveBeenCalledWith(
      "esc-301",
      {
        resolution_category: "warranty_approved",
        resolution_summary: "Issued replacement order.",
        resolution_notes: undefined,
      },
    );
  });

  it("enforces RBAC on assignment/resolution and blocks customer accounts", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(readOnlySupervisor);
    vi.mocked(escalationsApi.getEscalationDetailRequest).mockResolvedValue({
      supported: true,
      data: makeEscalationDetail(),
    });

    renderRoute("/escalations/esc-301");
    expect(
      await screen.findByText(
        /assignment and handoff controls require/i,
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /assign agent/i }),
    ).not.toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/escalations");
    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
