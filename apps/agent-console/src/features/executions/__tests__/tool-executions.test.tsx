import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as executionsApi from "@/features/executions/api/executions-api";
import type {
  ToolExecutionDetail,
  ToolExecutionListResponse,
} from "@/features/executions/types/execution.types";
import { maskSensitivePayload } from "@/features/executions/utils/mask-sensitive-data";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/executions/api/executions-api", () => ({
  getToolExecutionsRequest: vi.fn(),
  getToolExecutionDetailRequest: vi.fn(),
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

const supportAgentUser: UserProfile = {
  ...adminUser,
  id: "sup-1",
  email: "support@example.com",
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

describe("Tool Execution Monitoring & Trace Viewer (Phase 6.3)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
  });

  it("masks sensitive keys and bearer/api tokens recursively", () => {
    const masked = maskSensitivePayload({
      order_id: "ORD-1001",
      api_key: "gsk_supersecret12345",
      customer: {
        email: "alice@example.com",
        tier: "gold",
      },
      headers: "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig",
    }) as Record<string, unknown>;

    expect(masked.order_id).toBe("ORD-1001");
    expect(masked.api_key).toBe("[REDACTED]");
    expect((masked.customer as Record<string, unknown>).email).toBe("[REDACTED]");
    expect((masked.customer as Record<string, unknown>).tier).toBe("gold");
    expect(masked.headers).toBe("[REDACTED]");
  });

  it("renders execution overview, filters, and pagination on /executions", async () => {
    const user = userEvent.setup();
    const listResponse: ToolExecutionListResponse = {
      items: [
        {
          execution_id: "exec-101",
          tool_name: "lookup_order_status",
          agent_name: "Order Agent",
          conversation_id: "conv-55",
          status: "succeeded",
          started_at: "2026-12-17T10:00:00Z",
          completed_at: "2026-12-17T10:00:01Z",
          duration_ms: 420,
          initiated_by: "Supervisor Agent",
        },
      ],
      total: 15,
      page: 1,
      page_size: 10,
      overview: {
        total: 15,
        succeeded: 12,
        failed: 2,
        running: 1,
        pending_approval: 0,
        average_duration_ms: 380,
        top_tools: [{ tool_name: "lookup_order_status", count: 9 }],
      },
    };

    vi.mocked(executionsApi.getToolExecutionsRequest).mockResolvedValue({
      supported: true,
      data: listResponse,
    });

    renderRoute("/executions");

    expect(
      await screen.findByRole("heading", { name: /^tool executions$/i, level: 1 }),
    ).toBeInTheDocument();

    const kpiSection = screen.getByRole("region", {
      name: /tool execution overview metrics/i,
    });
    expect(await within(kpiSection).findByText("15")).toBeInTheDocument();
    expect(within(kpiSection).getByText("12")).toBeInTheDocument();

    expect(screen.getByText("exec-101")).toBeInTheDocument();
    expect(screen.getByText(/page 1 of 2/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(executionsApi.getToolExecutionsRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2 }),
    );

    await user.selectOptions(
      screen.getByLabelText(/filter by execution status/i),
      "failed",
    );
    expect(executionsApi.getToolExecutionsRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 1, status: "failed" }),
    );
  });

  it("handles backend-unavailable, empty, and error states with retry", async () => {
    const user = userEvent.setup();
    vi.mocked(executionsApi.getToolExecutionsRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce({
        supported: false,
        endpoint: "/api/v1/admin/ai/executions",
      })
      .mockResolvedValueOnce({
        supported: true,
        data: { items: [], total: 0, page: 1, page_size: 10 },
      });

    renderRoute("/executions");

    expect(
      await screen.findByText(/unable to load tool executions/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByText(
        /tool execution monitoring endpoint is not yet exposed/i,
      ),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /refresh/i }));
    expect(
      await screen.findByText(/no matching tool executions/i),
    ).toBeInTheDocument();
  });

  it("renders execution detail, masked payloads, trace timeline, and failure investigation", async () => {
    const detail: ToolExecutionDetail = {
      execution_id: "exec-err-1",
      tool_name: "issue_refund_quote",
      agent_name: "Refund Agent",
      conversation_id: "conv-77",
      status: "failed",
      started_at: "2026-12-17T11:00:00Z",
      completed_at: "2026-12-17T11:00:02Z",
      duration_ms: 1450,
      initiated_by: "Supervisor Agent",
      error_category: "ValidationError",
      error_message: "Order is outside return window.",
      input_payload: {
        order_id: "ORD-9001",
        api_key: "gsk_secret_value_12345",
      },
      output_payload: {
        ok: false,
      },
      execution_metadata: { region: "us-east" },
      retry_count: 1,
      retry_eligible: false,
      stack_trace: "Traceback: internal diagnostic line",
      trace_events: [
        {
          id: "t1",
          event_type: "agent_started",
          timestamp: "2026-12-17T11:00:00Z",
          agent_name: "Refund Agent",
          tool_name: null,
          duration_ms: null,
          status: "ok",
          error_details: null,
        },
        {
          id: "t2",
          event_type: "tool_execution_failed",
          timestamp: "2026-12-17T11:00:02Z",
          agent_name: "Refund Agent",
          tool_name: "issue_refund_quote",
          duration_ms: 1450,
          status: "failed",
          error_details: "Order is outside return window.",
        },
      ],
      tool_definition: {
        tool_name: "issue_refund_quote",
        description: "Calculates eligible refund amount for an order.",
        input_schema: { type: "object" },
        required_permissions: ["refunds:read"],
        classification: "read",
        associated_agents: ["Refund Agent"],
      },
    };

    vi.mocked(executionsApi.getToolExecutionDetailRequest).mockResolvedValue({
      supported: true,
      data: detail,
    });

    renderRoute("/executions/exec-err-1");

    expect(
      await screen.findByRole("heading", { name: /issue_refund_quote/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/ORD-9001/)).toBeInTheDocument();
    expect(screen.queryByText(/gsk_secret_value_12345/)).not.toBeInTheDocument();
    expect(screen.getByText(/\[REDACTED\]/)).toBeInTheDocument();
    expect(screen.getByText(/validationerror/i)).toBeInTheDocument();
    expect(
      screen.getByText(/traceback: internal diagnostic line/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/calculates eligible refund amount/i),
    ).toBeInTheDocument();

    // Support agent without admin:dashboard:read does not see stack trace
    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValue(supportAgentUser);
    renderRoute("/executions/exec-err-1");
    expect(
      await screen.findByText(/internal stack traces are restricted/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/traceback: internal diagnostic line/i),
    ).not.toBeInTheDocument();
  });

  it("enforces RBAC and blocks customer accounts on /executions", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/executions");

    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
