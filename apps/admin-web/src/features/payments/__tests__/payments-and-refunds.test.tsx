import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as paymentsApi from "@/features/payments/api/payments-api";
import type { PaymentResponse } from "@/features/payments/types/payment.types";
import * as refundsApi from "@/features/refunds/api/refunds-api";
import type { RefundResponse } from "@/features/refunds/types/refund.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/payments/api/payments-api", () => ({
  listAdminPaymentsRequest: vi.fn(),
  getAdminPaymentRequest: vi.fn(),
  listAdminPaymentTransactionsRequest: vi.fn(),
  getPaymentReconciliationReportRequest: vi.fn(),
}));

vi.mock("@/features/refunds/api/refunds-api", () => ({
  listAdminRefundsRequest: vi.fn(),
  getAdminRefundRequest: vi.fn(),
  listAdminRefundTransactionsRequest: vi.fn(),
}));

const financeAdminUser: UserProfile = {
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
    "payments:read",
    "payments:reconcile",
    "refunds:read",
    "orders:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const noFinanceUser: UserProfile = {
  ...financeAdminUser,
  id: "admin-no-fin",
  permissions: ["admin:dashboard:read"],
};

const samplePayment: PaymentResponse = {
  id: "pay-11111111-2222",
  order_id: "ord-11111111-2222",
  user_id: "cust-11111111-2222",
  provider: "sandbox",
  provider_payment_id: "sbx_pay_001",
  provider_order_id: "sbx_ord_001",
  amount: "208.00",
  refunded_amount: "0.00",
  currency: "USD",
  status: "captured",
  payment_method_type: "card",
  failure_code: null,
  failure_message: null,
  authorized_at: "2026-12-17T08:00:00Z",
  captured_at: "2026-12-17T08:01:00Z",
  failed_at: null,
  created_at: "2026-12-17T08:00:00Z",
  updated_at: "2026-12-17T08:01:00Z",
  transactions: [
    {
      id: "ptx-1",
      payment_id: "pay-11111111-2222",
      provider_transaction_id: "sbx_cap_001",
      transaction_type: "capture",
      amount: "208.00",
      currency: "USD",
      status: "succeeded",
      provider_response_reference: "ref_001",
      failure_code: null,
      created_at: "2026-12-17T08:01:00Z",
    },
  ],
};

const sampleRefund: RefundResponse = {
  id: "ref-11111111-2222",
  refund_number: "REF-2026-0001",
  order_id: "ord-11111111-2222",
  payment_id: "pay-11111111-2222",
  return_request_id: "ret-11111111-2222",
  user_id: "cust-11111111-2222",
  provider: "sandbox",
  provider_refund_id: "sbx_ref_001",
  amount: "50.00",
  currency: "USD",
  status: "succeeded",
  reason: "Defective item returned",
  failure_code: null,
  failure_message: null,
  requested_at: "2026-12-17T09:00:00Z",
  processed_at: "2026-12-17T09:05:00Z",
  created_at: "2026-12-17T09:00:00Z",
  updated_at: "2026-12-17T09:05:00Z",
  transactions: [
    {
      id: "rtx-1",
      refund_id: "ref-11111111-2222",
      provider_transaction_id: "sbx_rtx_001",
      transaction_type: "refund_succeeded",
      amount: "50.00",
      currency: "USD",
      status: "succeeded",
      provider_reference: "ref_rtx_001",
      created_at: "2026-12-17T09:05:00Z",
    },
  ],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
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

describe("Admin Payments & Refunds Management (Phase 5.6)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(financeAdminUser);
  });

  it("renders payments list, reconciliation report, filters, and pagination", async () => {
    const user = userEvent.setup();
    vi.mocked(paymentsApi.getPaymentReconciliationReportRequest).mockResolvedValue({
      generated_at: "2026-12-17T09:00:00Z",
      provider_captured_local_pending: [],
      local_captured_provider_failed: [],
      duplicate_provider_payment_ids: [],
      unprocessed_webhook_events: 0,
      stale_pending_payments: 0,
      total_discrepancies: 0,
    });
    vi.mocked(paymentsApi.listAdminPaymentsRequest).mockResolvedValue({
      items: [samplePayment],
      total: 25,
      limit: 20,
      offset: 0,
    });

    renderRoute("/payments");

    expect(await screen.findByRole("heading", { name: /^payments$/i })).toBeInTheDocument();
    expect(
      await screen.findByText(/no provider vs\. local payment discrepancies detected/i),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("$208.00")).length).toBeGreaterThanOrEqual(1);

    await user.selectOptions(screen.getByLabelText(/filter by payment status/i), "captured");
    await waitFor(() => {
      expect(paymentsApi.listAdminPaymentsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ status: "captured", offset: 0 }),
      );
    });

    await user.click(screen.getByRole("button", { name: /next/i }));
    await waitFor(() => {
      expect(paymentsApi.listAdminPaymentsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ offset: 20 }),
      );
    });
  });

  it("renders payment details and transaction events", async () => {
    vi.mocked(paymentsApi.getAdminPaymentRequest).mockResolvedValue(samplePayment);
    vi.mocked(paymentsApi.listAdminPaymentTransactionsRequest).mockResolvedValue(
      samplePayment.transactions,
    );

    renderRoute(`/payments/${samplePayment.id}`);

    expect(
      await screen.findByRole("heading", { name: new RegExp(samplePayment.id, "i") }),
    ).toBeInTheDocument();
    expect(await screen.findByText("sbx_cap_001")).toBeInTheDocument();
  });

  it("renders refunds list, filters, and refund details", async () => {
    const user = userEvent.setup();
    vi.mocked(refundsApi.listAdminRefundsRequest).mockResolvedValue({
      items: [sampleRefund],
      total: 1,
      limit: 20,
      offset: 0,
    });

    renderRoute("/refunds");

    expect(await screen.findByRole("heading", { name: /^refunds$/i })).toBeInTheDocument();
    expect((await screen.findAllByText("REF-2026-0001")).length).toBeGreaterThanOrEqual(1);

    await user.selectOptions(screen.getByLabelText(/filter by refund status/i), "succeeded");
    await waitFor(() => {
      expect(refundsApi.listAdminRefundsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ status: "succeeded" }),
      );
    });

    cleanup();
    vi.mocked(refundsApi.getAdminRefundRequest).mockResolvedValue(sampleRefund);
    vi.mocked(refundsApi.listAdminRefundTransactionsRequest).mockResolvedValue(
      sampleRefund.transactions,
    );

    renderRoute(`/refunds/${sampleRefund.id}`);
    expect(
      await screen.findByRole("heading", { name: /ref-2026-0001/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("sbx_rtx_001")).toBeInTheDocument();
  });

  it("enforces payments:read and refunds:read route guards", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noFinanceUser);
    renderRoute("/payments");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noFinanceUser);
    renderRoute("/refunds");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();
  });
});
