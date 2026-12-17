import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as fulfilmentApi from "@/features/fulfilment/api/fulfilment-api";
import type { AdminShipmentResponse } from "@/features/fulfilment/types/shipment.types";
import * as ordersApi from "@/features/orders/api/orders-api";
import type { AdminOrderResponse } from "@/features/orders/types/order.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/orders/api/orders-api", () => ({
  listAdminOrdersRequest: vi.fn(),
  getAdminOrderRequest: vi.fn(),
  updateAdminOrderStatusRequest: vi.fn(),
}));

vi.mock("@/features/fulfilment/api/fulfilment-api", () => ({
  listOrderShipmentsRequest: vi.fn(),
  createShipmentRequest: vi.fn(),
  packShipmentRequest: vi.fn(),
  dispatchShipmentRequest: vi.fn(),
  cancelShipmentRequest: vi.fn(),
  recordTrackingEventRequest: vi.fn(),
}));

const fullOrdersAdmin: UserProfile = {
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
    "orders:manage",
    "shipping:read",
    "shipping:manage",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const readOnlyOrdersUser: UserProfile = {
  ...fullOrdersAdmin,
  id: "orders-reader",
  permissions: ["admin:dashboard:read", "orders:read", "shipping:read"],
};

const noOrdersUser: UserProfile = {
  ...fullOrdersAdmin,
  id: "orders-none",
  permissions: ["admin:dashboard:read"],
};

const sampleOrder: AdminOrderResponse = {
  id: "ord-1",
  order_number: "ORD-20261217-ABCD",
  user_id: "cust-1",
  status: "confirmed",
  payment_status: "paid",
  fulfillment_status: "unfulfilled",
  currency: "USD",
  subtotal: "200.00",
  discount_amount: "20.00",
  tax_amount: "18.00",
  shipping_amount: "10.00",
  total_amount: "208.00",
  shipping_address_snapshot: {
    full_name: "Asha Rao",
    line1: "100 MG Road",
    city: "Bengaluru",
    state: "KA",
    postal_code: "560001",
    country: "IN",
  },
  billing_address_snapshot: {},
  shipping_method: "express",
  customer_notes: "Leave at reception",
  refund_required: false,
  confirmed_at: "2026-12-17T08:00:00Z",
  cancelled_at: null,
  created_at: "2026-12-17T07:55:00Z",
  updated_at: "2026-12-17T08:00:00Z",
  items: [
    {
      id: "item-1",
      product_id: "prod-1",
      variant_id: null,
      product_name_snapshot: "Studio Headphones",
      sku_snapshot: "WH-1000",
      variant_name_snapshot: "Matte Black",
      unit_price: "200.00",
      quantity: 1,
      line_subtotal: "200.00",
      currency: "USD",
      product_metadata_snapshot: {},
      created_at: "2026-12-17T07:55:00Z",
    },
  ],
  idempotency_key: "idem-12345678",
  status_history: [
    {
      id: "hist-1",
      order_id: "ord-1",
      previous_status: "pending",
      new_status: "confirmed",
      reason: "Payment captured",
      notes: null,
      changed_by: "admin-1",
      created_at: "2026-12-17T08:00:00Z",
    },
  ],
};

const sampleShipment: AdminShipmentResponse = {
  id: "ship-1",
  shipment_number: "SHP-2026-0001",
  order_id: "ord-1",
  carrier_code: "sandbox",
  carrier_shipment_id: null,
  tracking_number: "TRK-999111",
  tracking_url: null,
  shipping_method: "express",
  status: "packed",
  shipping_address_snapshot: {},
  shipped_at: null,
  estimated_delivery_at: null,
  delivered_at: null,
  cancelled_at: null,
  created_at: "2026-12-17T08:10:00Z",
  updated_at: "2026-12-17T08:15:00Z",
  items: [
    {
      id: "sitem-1",
      order_item_id: "item-1",
      quantity: 1,
      created_at: "2026-12-17T08:10:00Z",
    },
  ],
  tracking_events: [
    {
      id: "ev-1",
      event_code: "PACKED",
      status: "packed",
      description: "Order packed at warehouse",
      location: "BLR-1",
      event_timestamp: "2026-12-17T08:15:00Z",
      source: "internal",
      provider_event_id: null,
      actor_id: "admin-1",
      created_at: "2026-12-17T08:15:00Z",
    },
  ],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderOrdersRoute(initialPath: string): void {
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

describe("Admin Order Management & Fulfilment (Phase 5.4)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(fullOrdersAdmin);
  });

  it("renders orders list, filters by status, and paginates", async () => {
    const user = userEvent.setup();
    vi.mocked(ordersApi.listAdminOrdersRequest).mockResolvedValue({
      items: [sampleOrder],
      total: 25,
      limit: 20,
      offset: 0,
    });

    renderOrdersRoute("/orders");

    expect(await screen.findByRole("heading", { name: /^orders$/i })).toBeInTheDocument();
    expect(
      (await screen.findAllByText("ORD-20261217-ABCD")).length,
    ).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Asha Rao").length).toBeGreaterThanOrEqual(1);

    await user.selectOptions(screen.getByLabelText(/filter by order status/i), "confirmed");
    await waitFor(() => {
      expect(ordersApi.listAdminOrdersRequest).toHaveBeenCalledWith(
        expect.objectContaining({ status: "confirmed", offset: 0 }),
      );
    });

    await user.click(screen.getByRole("button", { name: /next/i }));
    await waitFor(() => {
      expect(ordersApi.listAdminOrdersRequest).toHaveBeenCalledWith(
        expect.objectContaining({ offset: 20 }),
      );
    });
  });

  it("renders order details, enforces allowed transitions, cancels with confirmation, and dispatches shipment", async () => {
    const user = userEvent.setup();
    vi.mocked(ordersApi.getAdminOrderRequest).mockResolvedValue(sampleOrder);
    vi.mocked(fulfilmentApi.listOrderShipmentsRequest).mockResolvedValue({
      items: [sampleShipment],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.mocked(ordersApi.updateAdminOrderStatusRequest).mockResolvedValue({
      ...sampleOrder,
      status: "processing",
    });
    vi.mocked(fulfilmentApi.dispatchShipmentRequest).mockResolvedValue({
      ...sampleShipment,
      status: "dispatched",
    });

    renderOrdersRoute("/orders/ord-1");

    expect(
      await screen.findByRole("heading", { name: /ord-20261217-abcd/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Studio Headphones")).toBeInTheDocument();
    expect(screen.getByText("SHP-2026-0001")).toBeInTheDocument();
    expect(screen.getByText(/order packed at warehouse/i)).toBeInTheDocument();

    // Allowed transitions for "confirmed" are ONLY "processing" and "cancelled"
    const select = screen.getByLabelText(/next status/i) as HTMLSelectElement;
    const optionValues = Array.from(select.options).map((o) => o.value);
    expect(optionValues).toEqual(["processing", "cancelled"]);

    // Update status to processing
    await user.type(screen.getByLabelText(/reason/i), "Warehouse started");
    await user.click(screen.getByRole("button", { name: /mark as processing/i }));
    await waitFor(() => {
      expect(ordersApi.updateAdminOrderStatusRequest).toHaveBeenCalledWith(
        "ord-1",
        expect.objectContaining({ status: "processing", reason: "Warehouse started" }),
      );
    });

    // Cancellation confirmation dialog
    await user.selectOptions(select, "cancelled");
    await user.click(screen.getByRole("button", { name: /cancel order/i }));
    expect(
      await screen.findByText(/cancelling this order releases active inventory reservations/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /confirm cancellation/i }));
    await waitFor(() => {
      expect(ordersApi.updateAdminOrderStatusRequest).toHaveBeenCalledWith(
        "ord-1",
        expect.objectContaining({ status: "cancelled" }),
      );
    });

    // Dispatch packed shipment
    await user.click(screen.getByRole("button", { name: /dispatch shipment/i }));
    await waitFor(() => {
      expect(fulfilmentApi.dispatchShipmentRequest).toHaveBeenCalledWith("ship-1");
    });
  });

  it("enforces orders:read route guard and hides manage actions without orders:manage/shipping:manage", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noOrdersUser);
    renderOrdersRoute("/orders");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(readOnlyOrdersUser);
    vi.mocked(ordersApi.getAdminOrderRequest).mockResolvedValue(sampleOrder);
    vi.mocked(fulfilmentApi.listOrderShipmentsRequest).mockResolvedValue({
      items: [sampleShipment],
      total: 1,
      limit: 50,
      offset: 0,
    });

    renderOrdersRoute("/orders/ord-1");
    expect(await screen.findByText("Studio Headphones")).toBeInTheDocument();
    expect(screen.getByText("orders:manage")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /dispatch shipment/i }),
    ).not.toBeInTheDocument();
  });
});
