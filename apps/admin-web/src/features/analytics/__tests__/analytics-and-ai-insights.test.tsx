import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as analyticsApi from "@/features/analytics/api/analytics-api";
import { buildAnalyticsSummaryCsv } from "@/features/analytics/utils/csv-export";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as dashboardApi from "@/features/dashboard/api/dashboard-api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/dashboard/api/dashboard-api", () => ({
  getOrderSummaryRequest: vi.fn(),
  getRecentOrdersRequest: vi.fn(),
  getInventorySummaryRequest: vi.fn(),
  getLowStockInventoryRequest: vi.fn(),
  getOutOfStockInventoryRequest: vi.fn(),
  getRefundSummaryRequest: vi.fn(),
  getPaymentReconciliationRequest: vi.fn(),
}));

vi.mock("@/features/analytics/api/analytics-api", () => ({
  getShipmentSummaryRequest: vi.fn(),
  getReviewSummaryRequest: vi.fn(),
  getReturnCountSummaryRequest: vi.fn(),
  getAiServiceStatusRequest: vi.fn(),
}));

const fullAnalyticsAdmin: UserProfile = {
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
    "orders:read",
    "inventory:read",
    "shipping:read",
    "reviews:read",
    "returns:read",
    "refunds:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const limitedAnalyticsAdmin: UserProfile = {
  ...fullAnalyticsAdmin,
  id: "admin-limited",
  permissions: ["admin:dashboard:read"],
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

describe("Admin Analytics & AI Insights (Phase 5.9)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(fullAnalyticsAdmin);
  });

  it("renders executive metrics, distribution charts, and refreshes data on /analytics", async () => {
    const user = userEvent.setup();
    vi.mocked(dashboardApi.getOrderSummaryRequest).mockResolvedValue({
      total_orders: 50,
      total_revenue: "15000.00",
      pending_orders: 4,
      cancelled_orders: 2,
      refund_required_orders: 1,
      by_status: [{ status: "delivered", count: 44, total_amount: "14000.00" }],
    });
    vi.mocked(dashboardApi.getRecentOrdersRequest).mockResolvedValue({
      items: [
        {
          id: "ord-1",
          order_number: "ORD-1",
          user_id: "u-1",
          status: "delivered",
          payment_status: "paid",
          fulfillment_status: "fulfilled",
          currency: "USD",
          subtotal: "100.00",
          discount_amount: "0.00",
          tax_amount: "0.00",
          shipping_amount: "0.00",
          total_amount: "100.00",
          shipping_address_snapshot: {},
          created_at: "2026-12-17T00:00:00Z",
          updated_at: "2026-12-17T00:00:00Z",
          items: [],
        },
      ],
      total: 50,
      limit: 1,
      offset: 0,
    });
    vi.mocked(dashboardApi.getInventorySummaryRequest).mockResolvedValue({
      total_records: 80,
      total_on_hand: 900,
      total_reserved: 40,
      total_available: 860,
      low_stock_count: 5,
      out_of_stock_count: 2,
    });
    vi.mocked(analyticsApi.getShipmentSummaryRequest).mockResolvedValue({
      total_shipments: 45,
      by_status: [{ status: "delivered", count: 40 }],
    });
    vi.mocked(analyticsApi.getReviewSummaryRequest).mockResolvedValue({
      total_reviews: 30,
      pending_reviews: 3,
      approved_reviews: 25,
      rejected_reviews: 1,
      hidden_reviews: 1,
      pending_reports: 2,
      average_rating: "4.65",
    });
    vi.mocked(analyticsApi.getReturnCountSummaryRequest).mockResolvedValue({ total: 6 });
    vi.mocked(dashboardApi.getRefundSummaryRequest).mockResolvedValue({
      items: [],
      total: 4,
      limit: 1,
      offset: 0,
    });

    renderRoute("/analytics");

    expect(
      await screen.findByRole("heading", { name: /business analytics/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("$15,000.00")).toBeInTheDocument();
    expect(screen.getByText("860")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();
    expect(screen.getByText("4.65 / 5")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^refresh$/i }));
    expect(dashboardApi.getOrderSummaryRequest).toHaveBeenCalledTimes(2);
  });

  it("enforces module permission gating on /analytics", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(limitedAnalyticsAdmin);
    renderRoute("/analytics");

    expect(
      await screen.findByRole("heading", { name: /business analytics/i }),
    ).toBeInTheDocument();

    expect(dashboardApi.getOrderSummaryRequest).not.toHaveBeenCalled();
    expect(analyticsApi.getShipmentSummaryRequest).not.toHaveBeenCalled();
    expect(analyticsApi.getReviewSummaryRequest).not.toHaveBeenCalled();
  });

  it("renders AI provider status and honest unavailable state on /ai-insights", async () => {
    vi.mocked(analyticsApi.getAiServiceStatusRequest).mockResolvedValue({
      configured: true,
      provider: "groq",
      model: "llama-3.3-70b-versatile",
      message: "Groq AI assistant is configured.",
    });

    renderRoute("/ai-insights");

    expect(
      await screen.findByRole("heading", { name: /ai operational insights/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/connected \(groq\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/admin ai insights endpoint is not yet implemented/i),
    ).toBeInTheDocument();

    cleanup();
  });

  it("builds safe aggregate CSV without PII", () => {
    const csv = buildAnalyticsSummaryCsv([
      { section: "Orders", metric: "Total Orders", value: 50 },
      { section: "Orders", metric: "Gross, Total", value: "15000.00" },
    ]);
    expect(csv).toBe('Section,Metric,Value\nOrders,Total Orders,50\nOrders,"Gross, Total",15000.00');
  });
});
