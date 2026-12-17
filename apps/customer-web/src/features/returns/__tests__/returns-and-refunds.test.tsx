import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import * as orderApi from "@/features/orders/api/order.api";
import type { Order, Refund } from "@/features/orders/types/order.types";
import * as returnsApi from "@/features/returns/api/returns-api";
import type {
  ReturnListResponse,
  ReturnRequest,
} from "@/features/returns/types/return.types";
import * as wishlistApi from "@/features/wishlist/api/wishlist.api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  registerRequest: vi.fn(),
  refreshTokensRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  updateMeRequest: vi.fn(),
}));

vi.mock("@/features/cart/api/cart.api", () => ({
  getCartSummaryRequest: vi.fn(),
  getCartRequest: vi.fn(),
  addCartItemRequest: vi.fn(),
  updateCartItemRequest: vi.fn(),
  removeCartItemRequest: vi.fn(),
  clearCartRequest: vi.fn(),
  getStoredGuestToken: vi.fn().mockReturnValue(null),
  clearStoredGuestToken: vi.fn(),
  mergeGuestCartRequest: vi.fn(),
}));

vi.mock("@/features/wishlist/api/wishlist.api", () => ({
  getDefaultWishlistRequest: vi.fn(),
  addWishlistItemRequest: vi.fn(),
  removeWishlistItemRequest: vi.fn(),
  clearWishlistRequest: vi.fn(),
}));

vi.mock("@/features/orders/api/order.api", () => ({
  getOrderByIdRequest: vi.fn(),
  listOrdersRequest: vi.fn(),
  cancelOrderRequest: vi.fn(),
  getOrderHistoryRequest: vi.fn(),
  listOrderShipmentsRequest: vi.fn(),
  getShipmentTrackingRequest: vi.fn(),
  listMyRefundsRequest: vi.fn(),
}));

vi.mock("@/features/returns/api/returns-api", () => ({
  listReturnsRequest: vi.fn(),
  getReturnByIdRequest: vi.fn(),
  createReturnRequest: vi.fn(),
  cancelReturnRequest: vi.fn(),
}));

const sampleOrder: Order = {
  id: "ord-1",
  order_number: "ORD-20261215-0001",
  user_id: "user-1",
  status: "delivered",
  payment_status: "paid",
  fulfillment_status: "fulfilled",
  currency: "USD",
  subtotal: "100.00",
  discount_amount: "0.00",
  tax_amount: "8.00",
  shipping_amount: "0.00",
  total_amount: "108.00",
  shipping_address_snapshot: {
    full_name: "Asha Patel",
    phone_number: "+14155550199",
    line1: "123 Market St",
    line2: null,
    city: "San Francisco",
    state: "CA",
    postal_code: "94105",
    country: "US",
  },
  billing_address_snapshot: {
    full_name: "Asha Patel",
    phone_number: "+14155550199",
    line1: "123 Market St",
    line2: null,
    city: "San Francisco",
    state: "CA",
    postal_code: "94105",
    country: "US",
  },
  shipping_method: "standard",
  customer_notes: null,
  refund_required: false,
  confirmed_at: null,
  cancelled_at: null,
  created_at: "2026-12-15T10:00:00Z",
  updated_at: "2026-12-15T10:00:00Z",
  items: [
    {
      id: "oi-1",
      product_id: "prod-1",
      variant_id: null,
      product_name_snapshot: "USB-C Hub",
      sku_snapshot: "HUB-01",
      variant_name_snapshot: null,
      unit_price: "50.00",
      quantity: 2,
      line_subtotal: "100.00",
      currency: "USD",
      product_metadata_snapshot: {},
      created_at: "2026-12-15T10:00:00Z",
    },
  ],
};

const sampleReturn: ReturnRequest = {
  id: "ret-1",
  return_number: "RET-20261217-ABCD",
  order_id: "ord-1",
  user_id: "user-1",
  status: "requested",
  return_reason: "defective",
  customer_description: "Port 1 stopped working.",
  return_carrier_code: null,
  return_tracking_number: null,
  return_shipment_reference: null,
  requested_at: "2026-12-17T10:00:00Z",
  approved_at: null,
  rejected_at: null,
  received_at: null,
  inspected_at: null,
  completed_at: null,
  rejection_reason: null,
  created_at: "2026-12-17T10:00:00Z",
  updated_at: "2026-12-17T10:00:00Z",
  items: [
    {
      id: "ri-1",
      order_item_id: "oi-1",
      quantity_requested: 1,
      quantity_approved: 0,
      quantity_received: 0,
      quantity_accepted: 0,
      quantity_rejected: 0,
      quantity_restocked: 0,
      condition: null,
      inspection_notes: null,
      created_at: "2026-12-17T10:00:00Z",
      updated_at: "2026-12-17T10:00:00Z",
    },
  ],
  status_history: [],
};

const sampleRefund: Refund = {
  id: "ref-1",
  refund_number: "RFD-20261217-001",
  order_id: "ord-1",
  payment_id: "pay-1",
  return_request_id: "ret-1",
  user_id: "user-1",
  provider: "sandbox",
  provider_refund_id: "sr_123",
  amount: "54.00",
  currency: "USD",
  status: "succeeded",
  reason: "Defective return",
  failure_code: null,
  failure_message: null,
  requested_at: "2026-12-17T11:00:00Z",
  processed_at: "2026-12-17T11:05:00Z",
  created_at: "2026-12-17T11:00:00Z",
  updated_at: "2026-12-17T11:05:00Z",
};

function LocationDisplay(): JSX.Element {
  const location = useLocation();
  return <div data-testid="current-location">{`${location.pathname}${location.search}`}</div>;
}

function TestRoutes(): JSX.Element | null {
  return (
    <>
      {useRoutes(appRoutes)}
      <LocationDisplay />
    </>
  );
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
          <TestRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

function authenticateUser(): void {
  tokenStore.setTokens("access-token", "refresh-token");
  vi.mocked(authApi.getMeRequest).mockResolvedValue({
    id: "user-1",
    email: "asha@example.com",
    first_name: "Asha",
    last_name: "Patel",
    phone_number: "+14155550199",
    is_active: true,
    is_verified: true,
    roles: ["customer"],
    permissions: [],
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  });
  vi.mocked(wishlistApi.getDefaultWishlistRequest).mockResolvedValue({
    id: "wl-1",
    name: "Saved Items",
    is_default: true,
    item_count: 0,
    items: [],
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  });
}

describe("Customer Returns & Refunds (Phase 4.6)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 0,
      total_quantity: 0,
      subtotal: "0.00",
      has_unavailable_items: false,
    });
    vi.mocked(orderApi.listMyRefundsRequest).mockResolvedValue({
      items: [sampleRefund],
      total: 1,
      limit: 50,
      offset: 0,
    });
  });

  it("redirects unauthenticated users from /account/returns to /login", async () => {
    renderRoute("/account/returns");

    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("shows loading skeleton then renders return history and empty state", async () => {
    authenticateUser();
    let resolveReturns!: (val: ReturnListResponse) => void;
    vi.mocked(returnsApi.listReturnsRequest).mockReturnValueOnce(
      new Promise<ReturnListResponse>((resolve) => {
        resolveReturns = resolve;
      }),
    );

    renderRoute("/account/returns");
    expect(await screen.findByLabelText("Loading returns")).toBeInTheDocument();

    resolveReturns({ items: [], total: 0, limit: 10, offset: 0 });
    expect(
      await screen.findByRole("heading", { name: /no return requests yet/i }),
    ).toBeInTheDocument();
  });

  it("validates return form, submits return request, prevents duplicate submit, and shows details + refund", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValue(sampleOrder);
    vi.mocked(returnsApi.getReturnByIdRequest).mockResolvedValue(sampleReturn);

    let resolveCreate!: (val: ReturnRequest) => void;
    vi.mocked(returnsApi.createReturnRequest).mockReturnValueOnce(
      new Promise<ReturnRequest>((resolve) => {
        resolveCreate = resolve;
      }),
    );

    renderRoute("/account/orders/ord-1/return");

    expect(
      await screen.findByRole("heading", { name: /request a return/i }),
    ).toBeInTheDocument();

    // Submitting without selecting any item shows validation error
    await user.click(screen.getByRole("button", { name: /submit return request/i }));
    expect(
      await screen.findByText(/select at least one item to return/i),
    ).toBeInTheDocument();

    // Select item, set quantity to 1, enter description, and submit
    await user.click(screen.getByRole("checkbox"));
    await user.type(screen.getByLabelText(/additional details/i), "Port 1 stopped working.");
    await user.click(screen.getByRole("button", { name: /submit return request/i }));

    expect(screen.getByRole("button", { name: /submitting return/i })).toBeDisabled();
    expect(returnsApi.createReturnRequest).toHaveBeenCalledWith({
      order_id: "ord-1",
      return_reason: "defective",
      customer_description: "Port 1 stopped working.",
      items: [{ order_item_id: "oi-1", quantity: 1 }],
    });

    resolveCreate(sampleReturn);

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent(
        "/account/returns/ret-1",
      );
    });

    expect(await screen.findByText("RET-20261217-ABCD")).toBeInTheDocument();
    expect(await screen.findByText("RFD-20261217-001")).toBeInTheDocument();
    expect(screen.getByText("$54.00 (USD)")).toBeInTheDocument();
  });

  it("displays backend ineligible order error on return submission failure", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(sampleOrder);

    const conflictError = new AxiosError(
      "Conflict",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 409,
        statusText: "Conflict",
        headers: new AxiosHeaders(),
        config: { headers: new AxiosHeaders() },
        data: { detail: "Return window has expired for this order." },
      },
    );
    vi.mocked(returnsApi.createReturnRequest).mockRejectedValueOnce(conflictError);

    renderRoute("/account/orders/ord-1/return");

    expect(await screen.findByRole("checkbox")).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /submit return request/i }));

    expect(
      await screen.findByText(/return window has expired for this order/i),
    ).toBeInTheDocument();
  });
});
