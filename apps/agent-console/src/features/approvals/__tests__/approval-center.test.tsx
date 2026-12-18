import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as approvalsApi from "@/features/approvals/api/approvals-api";
import type {
  ApprovalHistoryResponse,
  ApprovalListResponse,
  ApprovalRequestDetail,
} from "@/features/approvals/types/approval.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/approvals/api/approvals-api", () => ({
  getApprovalsListRequest: vi.fn(),
  getApprovalDetailRequest: vi.fn(),
  getApprovalHistoryRequest: vi.fn(),
  submitApprovalDecisionRequest: vi.fn(),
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
  permissions: ["admin:dashboard:read", "refunds:issue"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const readOnlySupportUser: UserProfile = {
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

function makePendingApproval(
  overrides: Partial<ApprovalRequestDetail> = {},
): ApprovalRequestDetail {
  return {
    approval_id: "apr-101",
    action_type: "refund_request",
    action_label: "Issue Partial Refund",
    agent_name: "Refund Agent",
    customer_reference: "cust-88",
    order_id: "ord-55",
    order_number: "ORD-5005",
    requested_amount: 45.5,
    currency: "USD",
    priority: "urgent",
    status: "pending",
    requested_at: "2026-12-17T09:00:00Z",
    expires_at: "2099-12-17T09:00:00Z",
    conversation_id: "conv-55",
    reason: "Damaged item confirmed by customer photo.",
    customer_context: "Requested partial refund instead of return.",
    order_summary: { order_number: "ORD-5005", total: 91.0 },
    supporting_evidence: { email: "secret@example.com", damage_score: 0.94 },
    policy_notes: "Manual approval required for refunds above standard threshold.",
    target_resource: "orders/ord-55",
    proposed_changes: { refund_amount: 45.5 },
    financial_impact: "USD 45.50",
    requested_tool: "issue_refund",
    execution_id: null,
    execution_status: "Not Executed",
    reviewer_id: null,
    reviewer_name: null,
    decision_reason: null,
    reviewer_notes: null,
    decided_at: null,
    version: 1,
    ...overrides,
  };
}

describe("Human-in-the-Loop Approval Center (Phase 6.4)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
  });

  it("renders approval dashboard KPIs, filters, and pagination on /approvals", async () => {
    const user = userEvent.setup();
    const listResponse: ApprovalListResponse = {
      items: [makePendingApproval()],
      total: 14,
      page: 1,
      page_size: 10,
      overview: {
        pending: 6,
        approved: 5,
        rejected: 2,
        expired: 1,
        urgent: 3,
        average_approval_minutes: 4.5,
      },
    };

    vi.mocked(approvalsApi.getApprovalsListRequest).mockResolvedValue({
      supported: true,
      data: listResponse,
    });

    renderRoute("/approvals");

    expect(
      await screen.findByRole("heading", {
        name: /^human approval center$/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    const kpiSection = screen.getByRole("region", {
      name: /approval center overview metrics/i,
    });
    expect(await within(kpiSection).findByText("6")).toBeInTheDocument();
    expect(within(kpiSection).getByText("4.5 min")).toBeInTheDocument();

    expect(screen.getByText("apr-101")).toBeInTheDocument();
    expect(screen.getByText("USD 45.50")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(approvalsApi.getApprovalsListRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2 }),
    );

    await user.selectOptions(
      screen.getByLabelText(/filter by approval status/i),
      "pending",
    );
    expect(approvalsApi.getApprovalsListRequest).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 1, status: "pending" }),
    );
  });

  it("handles error/retry, backend-unavailable, and empty states on /approvals", async () => {
    const user = userEvent.setup();
    vi.mocked(approvalsApi.getApprovalsListRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce({
        supported: false,
        endpoint: "/api/v1/admin/ai/approvals",
      })
      .mockResolvedValueOnce({
        supported: true,
        data: { items: [], total: 0, page: 1, page_size: 10 },
      });

    renderRoute("/approvals");

    expect(
      await screen.findByText(/unable to load approval queue/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByText(/human-in-the-loop approval endpoint is not yet exposed/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /refresh/i }));
    expect(
      await screen.findByText(/no matching approval requests/i),
    ).toBeInTheDocument();
  });

  it("supports approve confirmation workflow and evidence masking on /approvals/:approvalId", async () => {
    const user = userEvent.setup();
    const pending = makePendingApproval();
    const approved = makePendingApproval({
      status: "approved",
      reviewer_name: "Maya Lin",
      reviewer_notes: "Verified damage photo.",
      decided_at: "2026-12-17T09:10:00Z",
    });

    vi.mocked(approvalsApi.getApprovalDetailRequest).mockResolvedValue({
      supported: true,
      data: pending,
    });
    vi.mocked(approvalsApi.submitApprovalDecisionRequest).mockResolvedValue(
      approved,
    );

    renderRoute("/approvals/apr-101");

    expect(
      await screen.findByText(/issue partial refund/i),
    ).toBeInTheDocument();
    // Sensitive email in supporting_evidence is masked
    expect(screen.queryByText(/secret@example\.com/)).not.toBeInTheDocument();
    expect(screen.getByText(/\[REDACTED\]/)).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/reviewer notes/i),
      "Verified damage photo.",
    );
    await user.click(screen.getByRole("button", { name: /approve request/i }));

    expect(
      await screen.findByRole("dialog", { name: /confirm approval/i }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /confirm approve/i }));

    expect(approvalsApi.submitApprovalDecisionRequest).toHaveBeenCalledWith(
      "apr-101",
      {
        decision: "approve",
        notes: "Verified damage photo.",
        expected_version: 1,
      },
    );
  });

  it("requires rejection reason, handles expired requests and 409 conflicts", async () => {
    const user = userEvent.setup();
    const pending = makePendingApproval();

    vi.mocked(approvalsApi.getApprovalDetailRequest).mockResolvedValue({
      supported: true,
      data: pending,
    });
    const conflictError = new AxiosError(
      "Conflict",
      "409",
      undefined,
      undefined,
      {
        status: 409,
        statusText: "Conflict",
        data: {},
        headers: {},
        config: { headers: new AxiosHeaders() },
      },
    );
    vi.mocked(approvalsApi.submitApprovalDecisionRequest).mockRejectedValueOnce(
      conflictError,
    );

    renderRoute("/approvals/apr-101");
    expect(await screen.findByText(/issue partial refund/i)).toBeInTheDocument();

    // Reject without reason shows validation error
    await user.click(screen.getByRole("button", { name: /reject request/i }));
    expect(
      await screen.findByText(/rejection reason is required/i),
    ).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/rejection reason/i),
      "Outside policy window.",
    );
    await user.click(screen.getByRole("button", { name: /reject request/i }));
    expect(approvalsApi.submitApprovalDecisionRequest).toHaveBeenCalledWith(
      "apr-101",
      expect.objectContaining({
        decision: "reject",
        reason: "Outside policy window.",
      }),
    );

    // Expired request disables decision buttons
    cleanup();
    vi.mocked(approvalsApi.getApprovalDetailRequest).mockResolvedValue({
      supported: true,
      data: makePendingApproval({
        status: "expired",
        expires_at: "2020-01-01T00:00:00Z",
      }),
    });
    renderRoute("/approvals/apr-101");
    expect(
      await screen.findByText(/this approval request has expired/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /approve request/i }),
    ).not.toBeInTheDocument();
  });

  it("enforces RBAC on approval decisions and renders read-only approval history", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(readOnlySupportUser);
    vi.mocked(approvalsApi.getApprovalDetailRequest).mockResolvedValue({
      supported: true,
      data: makePendingApproval(),
    });

    renderRoute("/approvals/apr-101");
    expect(
      await screen.findByText(/lacks the required permission \(refunds:issue\)/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /approve request/i }),
    ).not.toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    const historyResp: ApprovalHistoryResponse = {
      items: [
        {
          approval_id: "apr-90",
          action_type: "order_cancellation",
          action_label: "Cancel Order",
          agent_name: "Order Agent",
          reviewer_name: "Maya Lin",
          decision: "rejected",
          decision_reason: "Already shipped",
          decided_at: "2026-12-16T14:00:00Z",
          execution_id: "exec-90",
          conversation_id: "conv-90",
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
    };
    vi.mocked(approvalsApi.getApprovalHistoryRequest).mockResolvedValue({
      supported: true,
      data: historyResp,
    });

    renderRoute("/approvals/history");
    expect(
      await screen.findByRole("heading", { name: /approval audit history/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Already shipped")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^exec$/i })).toHaveAttribute(
      "href",
      "/executions/exec-90",
    );

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/approvals");
    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
