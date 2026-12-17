import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as dashboardApi from "@/features/dashboard/api/dashboard-api";
import * as healthApi from "@/features/dashboard/api/health.api";
import { tokenStore } from "@/lib/api-client";
import { formatCurrency, formatDateTime, formatNumber } from "@/lib/utils";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/dashboard/api/health.api", () => ({
  getHealthRequest: vi.fn(),
  getReadinessRequest: vi.fn(),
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

const fullAdminUser: UserProfile = {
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
    "refunds:read",
    "payments:reconcile",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const limitedDashboardUser: UserProfile = {
  ...fullAdminUser,
  id: "admin-limited",
  permissions: ["admin:dashboard:read"],
};

function DashboardRoutes(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderDashboard(): void {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={["/"]}>
          <DashboardRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Admin Dashboard & Business Metrics (Phase 5.1)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(fullAdminUser);
    vi.mocked(authApi.verifyAdminAccessRequest).mockResolvedValue({
      message: "Admin access verified.",
      user_id: "admin-1",
      roles: ["admin"],
    });
    vi.mocked(healthApi.getHealthRequest).mockResolvedValue({ status: "ok" });
    vi.mocked(healthApi.getReadinessRequest).mockResolvedValue({
      status: "ready",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("renders KPI metrics, order status chart, recent orders, inventory alerts, and honest unavailable states", async () => {
    vi.mocked(dashboardApi.getOrderSummaryRequest).mockResolvedValue({
      total_orders: 42,
      total_revenue: "12540.50",
      pending_orders: 5,
      cancelled_orders: 2,
      refund_required_orders: 1,
      by_status: [
        { status: "delivered", count: 35, total_amount: "10500.00" },
        { status: "pending", count: 5, total_amount: "1540.50" },
        { status: "cancelled", count: 2, total_amount: "500.00" },
      ],
    });
    vi.mocked(dashboardApi.getRecentOrdersRequest).mockResolvedValue({
      items: [
        {
          id: "ord-1",
          order_number: "ORD-2026-0042",
          user_id: "cust-1",
          status: "delivered",
          payment_status: "paid",
          fulfillment_status: "delivered",
          currency: "USD",
          subtotal: "240.00",
          discount_amount: "0.00",
          tax_amount: "24.00",
          shipping_amount: "10.00",
          total_amount: "274.00",
          shipping_address_snapshot: { full_name: "Asha Rao", city: "Bengaluru" },
          created_at: "2026-12-16T09:00:00Z",
          updated_at: "2026-12-16T09:30:00Z",
          items: [],
        },
      ],
      total: 42,
      limit: 8,
      offset: 0,
    });
    vi.mocked(dashboardApi.getInventorySummaryRequest).mockResolvedValue({
      total_records: 120,
      total_on_hand: 1500,
      total_reserved: 60,
      total_available: 1440,
      low_stock_count: 3,
      out_of_stock_count: 1,
    });
    vi.mocked(dashboardApi.getLowStockInventoryRequest).mockResolvedValue({
      items: [
        {
          id: "inv-low-1",
          product_id: "prod-11111111-2222",
          variant_id: null,
          warehouse_code: "BLR-1",
          on_hand_quantity: 5,
          reserved_quantity: 2,
          available_quantity: 3,
          reorder_level: 10,
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-16T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
      alert_type: "low_stock",
    });
    vi.mocked(dashboardApi.getOutOfStockInventoryRequest).mockResolvedValue({
      items: [
        {
          id: "inv-out-1",
          product_id: "prod-99999999-8888",
          variant_id: null,
          warehouse_code: "DEL-1",
          on_hand_quantity: 0,
          reserved_quantity: 0,
          available_quantity: 0,
          reorder_level: 5,
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-16T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
      alert_type: "out_of_stock",
    });
    vi.mocked(dashboardApi.getRefundSummaryRequest).mockResolvedValue({
      items: [],
      total: 4,
      limit: 1,
      offset: 0,
    });
    vi.mocked(dashboardApi.getPaymentReconciliationRequest).mockResolvedValue({
      generated_at: "2026-12-17T08:00:00Z",
      unprocessed_webhook_events: 0,
      stale_pending_payments: 1,
      total_discrepancies: 1,
    });

    renderDashboard();

    expect(
      await screen.findByRole("heading", { name: /admin overview/i }),
    ).toBeInTheDocument();

    // KPI values from backend
    expect(await screen.findByText("$12,540.50")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("1,440")).toBeInTheDocument();

    // Order status chart
    expect(
      screen.getByRole("img", { name: /order status distribution across 3 statuses/i }),
    ).toBeInTheDocument();

    // Recent orders table (desktop + mobile)
    expect(screen.getAllByText("ORD-2026-0042").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Asha Rao").length).toBeGreaterThanOrEqual(1);

    // Inventory alerts
    expect(screen.getByText("BLR-1")).toBeInTheDocument();
    expect(screen.getByText("DEL-1")).toBeInTheDocument();
    expect(screen.getAllByText(/out of stock/i).length).toBeGreaterThanOrEqual(1);

    // Honest unavailable states (no fabricated data)
    expect(
      screen.getByText(/time-series analytics endpoint not yet available/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/activity feed not yet exposed by the backend/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/backend customer summary endpoint unavailable/i),
    ).toBeInTheDocument();
  });

  it("shows empty states when orders and inventory alerts are empty", async () => {
    vi.mocked(dashboardApi.getOrderSummaryRequest).mockResolvedValue({
      total_orders: 0,
      total_revenue: "0.00",
      pending_orders: 0,
      cancelled_orders: 0,
      refund_required_orders: 0,
      by_status: [],
    });
    vi.mocked(dashboardApi.getRecentOrdersRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 8,
      offset: 0,
    });
    vi.mocked(dashboardApi.getInventorySummaryRequest).mockResolvedValue({
      total_records: 10,
      total_on_hand: 100,
      total_reserved: 0,
      total_available: 100,
      low_stock_count: 0,
      out_of_stock_count: 0,
    });
    vi.mocked(dashboardApi.getLowStockInventoryRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      total_pages: 0,
      alert_type: "low_stock",
    });
    vi.mocked(dashboardApi.getOutOfStockInventoryRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      total_pages: 0,
      alert_type: "out_of_stock",
    });
    vi.mocked(dashboardApi.getRefundSummaryRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 1,
      offset: 0,
    });
    vi.mocked(dashboardApi.getPaymentReconciliationRequest).mockResolvedValue({
      generated_at: "2026-12-17T08:00:00Z",
      unprocessed_webhook_events: 0,
      stale_pending_payments: 0,
      total_discrepancies: 0,
    });

    renderDashboard();

    expect(await screen.findByText(/no order data available/i)).toBeInTheDocument();
    expect(screen.getByText(/no orders found/i)).toBeInTheDocument();
    expect(screen.getByText(/all stock levels healthy/i)).toBeInTheDocument();
  });

  it("handles API errors with retry and enforces permission-based gating", async () => {
    const user = userEvent.setup();
    vi.mocked(dashboardApi.getOrderSummaryRequest).mockRejectedValueOnce(
      new Error("Network error"),
    );
    vi.mocked(dashboardApi.getRecentOrdersRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 8,
      offset: 0,
    });
    vi.mocked(dashboardApi.getInventorySummaryRequest).mockResolvedValue({
      total_records: 0,
      total_on_hand: 0,
      total_reserved: 0,
      total_available: 0,
      low_stock_count: 0,
      out_of_stock_count: 0,
    });
    vi.mocked(dashboardApi.getLowStockInventoryRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      total_pages: 0,
      alert_type: "low_stock",
    });
    vi.mocked(dashboardApi.getOutOfStockInventoryRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      total_pages: 0,
      alert_type: "out_of_stock",
    });
    vi.mocked(dashboardApi.getRefundSummaryRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 1,
      offset: 0,
    });
    vi.mocked(dashboardApi.getPaymentReconciliationRequest).mockResolvedValue({
      generated_at: "2026-12-17T08:00:00Z",
      unprocessed_webhook_events: 0,
      stale_pending_payments: 0,
      total_discrepancies: 0,
    });

    renderDashboard();

    expect(
      await screen.findByText(/unable to load order status distribution/i),
    ).toBeInTheDocument();

    vi.mocked(dashboardApi.getOrderSummaryRequest).mockResolvedValueOnce({
      total_orders: 1,
      total_revenue: "99.00",
      pending_orders: 0,
      cancelled_orders: 0,
      refund_required_orders: 0,
      by_status: [{ status: "confirmed", count: 1, total_amount: "99.00" }],
    });

    await user.click(screen.getByRole("button", { name: /retry/i }));
    await waitFor(() => {
      expect(screen.getByText(/confirmed/i)).toBeInTheDocument();
    });
  });

  it("does not call restricted endpoints when admin lacks module permissions", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(limitedDashboardUser);

    renderDashboard();

    expect(
      await screen.findByRole("heading", { name: /admin overview/i }),
    ).toBeInTheDocument();

    expect(dashboardApi.getOrderSummaryRequest).not.toHaveBeenCalled();
    expect(dashboardApi.getRecentOrdersRequest).not.toHaveBeenCalled();
    expect(dashboardApi.getInventorySummaryRequest).not.toHaveBeenCalled();
    expect(dashboardApi.getRefundSummaryRequest).not.toHaveBeenCalled();
    expect(screen.getAllByText(/requires orders:read permission/i).length).toBeGreaterThanOrEqual(
      1,
    );
  });

  it("formats currency, numbers, and dates safely without assuming INR or fabricating zeros", () => {
    expect(formatCurrency(null, "USD")).toBe("—");
    expect(formatCurrency(undefined)).toBe("—");
    expect(formatCurrency("1250.5", "USD")).toBe("$1,250.50");
    expect(formatCurrency("1250.5", null)).toBe("1,250.50");
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(1440)).toBe("1,440");
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime("not-a-date")).toBe("—");
  });
});
