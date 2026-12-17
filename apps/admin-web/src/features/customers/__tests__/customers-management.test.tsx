import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as customersApi from "@/features/customers/api/customers-api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/customers/api/customers-api", () => ({
  listCustomerOrdersRequest: vi.fn(),
  listCustomerReturnsRequest: vi.fn(),
  listCustomerPaymentsRequest: vi.fn(),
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
    "admin:users:manage",
    "orders:read",
    "returns:read",
    "payments:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const limitedCustomerAdmin: UserProfile = {
  ...fullAdminUser,
  id: "admin-limited",
  permissions: ["admin:dashboard:read", "admin:users:manage"],
};

const noUserAccessAdmin: UserProfile = {
  ...fullAdminUser,
  id: "admin-no-users",
  permissions: ["admin:dashboard:read"],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderCustomersRoute(initialPath: string): void {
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

describe("Admin Customer Management (Phase 5.5)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(fullAdminUser);
  });

  it("validates UUID lookup on /customers and navigates to customer context", async () => {
    const user = userEvent.setup();
    const targetUuid = "550e8400-e29b-41d4-a716-446655440000";

    vi.mocked(customersApi.listCustomerOrdersRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.mocked(customersApi.listCustomerReturnsRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.mocked(customersApi.listCustomerPaymentsRequest).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });

    renderCustomersRoute("/customers");

    expect(
      await screen.findByRole("heading", { name: /^customers$/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/admin customer directory endpoint not yet exposed/i),
    ).toBeInTheDocument();

    // Invalid UUID
    await user.type(screen.getByLabelText(/customer user id/i), "not-a-uuid");
    await user.click(screen.getByRole("button", { name: /open customer context/i }));
    expect(await screen.findByText(/please enter a valid customer uuid/i)).toBeInTheDocument();

    // Valid UUID
    await user.clear(screen.getByLabelText(/customer user id/i));
    await user.type(screen.getByLabelText(/customer user id/i), targetUuid);
    await user.click(screen.getByRole("button", { name: /open customer context/i }));

    expect(
      await screen.findByRole("heading", { name: /customer context/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(`User ID: ${targetUuid}`)).toBeInTheDocument();
  });

  it("renders customer orders, returns, payments, and honest unavailable states on /customers/:customerId", async () => {
    const user = userEvent.setup();
    const targetUuid = "550e8400-e29b-41d4-a716-446655440000";

    vi.mocked(customersApi.listCustomerOrdersRequest).mockRejectedValueOnce(
      new Error("Orders unavailable"),
    );
    vi.mocked(customersApi.listCustomerReturnsRequest).mockResolvedValue({
      items: [
        {
          id: "ret-1",
          return_number: "RET-2026-0001",
          order_id: "ord-1",
          user_id: targetUuid,
          status: "approved",
          return_reason: "defective",
          requested_at: "2026-12-16T10:00:00Z",
          created_at: "2026-12-16T10:00:00Z",
          updated_at: "2026-12-16T10:00:00Z",
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });
    vi.mocked(customersApi.listCustomerPaymentsRequest).mockResolvedValue({
      items: [
        {
          id: "pay-1",
          order_id: "ord-1",
          user_id: targetUuid,
          provider: "sandbox",
          amount: "208.00",
          refunded_amount: "0.00",
          currency: "USD",
          status: "paid",
          payment_method_type: "card",
          created_at: "2026-12-16T09:00:00Z",
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });

    renderCustomersRoute(`/customers/${targetUuid}`);

    expect(
      await screen.findByText(/failed to load customer orders/i),
    ).toBeInTheDocument();

    // Retry customer orders
    vi.mocked(customersApi.listCustomerOrdersRequest).mockResolvedValueOnce({
      items: [
        {
          id: "ord-1",
          order_number: "ORD-20261216-9999",
          user_id: targetUuid,
          status: "delivered",
          payment_status: "paid",
          fulfillment_status: "fulfilled",
          currency: "USD",
          subtotal: "198.00",
          discount_amount: "0.00",
          tax_amount: "0.00",
          shipping_amount: "10.00",
          total_amount: "208.00",
          shipping_address_snapshot: { full_name: "Asha Rao" },
          billing_address_snapshot: {},
          shipping_method: "standard",
          customer_notes: null,
          refund_required: false,
          confirmed_at: null,
          cancelled_at: null,
          created_at: "2026-12-16T09:00:00Z",
          updated_at: "2026-12-16T09:00:00Z",
          items: [],
          idempotency_key: "idem-12345678",
          status_history: [],
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText("ORD-20261216-9999")).toBeInTheDocument();
    expect(screen.getByText("RET-2026-0001")).toBeInTheDocument();
    expect(screen.getAllByText("$208.00")).toHaveLength(2);
    expect(
      screen.getByText(/no support ticket module is exposed/i),
    ).toBeInTheDocument();
  });

  it("enforces admin:users:manage route guard and permission-gates sub-queries", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noUserAccessAdmin);
    renderCustomersRoute("/customers");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(limitedCustomerAdmin);
    renderCustomersRoute("/customers/550e8400-e29b-41d4-a716-446655440000");
    expect(
      await screen.findByRole("heading", { name: /customer context/i }),
    ).toBeInTheDocument();

    expect(customersApi.listCustomerOrdersRequest).not.toHaveBeenCalled();
    expect(customersApi.listCustomerReturnsRequest).not.toHaveBeenCalled();
    expect(customersApi.listCustomerPaymentsRequest).not.toHaveBeenCalled();
    expect(screen.getByText("orders:read")).toBeInTheDocument();
    expect(screen.getByText("returns:read")).toBeInTheDocument();
    expect(screen.getByText("payments:read")).toBeInTheDocument();
  });
});
