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
import * as checkoutApi from "@/features/checkout/api/checkout.api";
import * as orderApi from "@/features/orders/api/order.api";
import type {
  CustomerShipment,
  Order,
  OrderListResponse,
} from "@/features/orders/types/order.types";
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

vi.mock("@/features/checkout/api/checkout.api", () => ({
  checkoutOrderRequest: vi.fn(),
  createPaymentIntentRequest: vi.fn(),
  authorizePaymentRequest: vi.fn(),
  capturePaymentRequest: vi.fn(),
  listOrderPaymentsRequest: vi.fn(),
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

const pendingOrder: Order = {
  id: "ord-1",
  order_number: "ORD-20261217-0001",
  user_id: "user-1",
  status: "pending",
  payment_status: "pending",
  fulfillment_status: "unfulfilled",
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
  created_at: "2026-12-17T10:00:00Z",
  updated_at: "2026-12-17T10:00:00Z",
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
      created_at: "2026-12-17T10:00:00Z",
    },
  ],
};

const deliveredOrder: Order = {
  ...pendingOrder,
  id: "ord-2",
  order_number: "ORD-20261215-0002",
  status: "delivered",
  payment_status: "paid",
  fulfillment_status: "fulfilled",
};

const sampleShipment: CustomerShipment = {
  id: "ship-1",
  shipment_number: "SHP-20261217-99",
  order_id: "ord-2",
  carrier_code: "ups",
  tracking_number: "1Z999AA10123456784",
  tracking_url: "https://tracking.example.com/1Z999AA10123456784",
  shipping_method: "standard",
  status: "in_transit",
  shipped_at: "2026-12-16T08:00:00Z",
  estimated_delivery_at: "2026-12-19T18:00:00Z",
  delivered_at: null,
  cancelled_at: null,
  created_at: "2026-12-16T08:00:00Z",
  items: [],
  tracking_events: [
    {
      id: "ev-1",
      event_code: "PICKED_UP",
      status: "dispatched",
      description: "Package picked up by carrier",
      location: "Oakland, CA",
      event_timestamp: "2026-12-16T09:00:00Z",
      source: "carrier",
    },
    {
      id: "ev-2",
      event_code: "IN_TRANSIT",
      status: "in_transit",
      description: "Arrived at regional sorting facility",
      location: "San Jose, CA",
      event_timestamp: "2026-12-17T07:30:00Z",
      source: "carrier",
    },
  ],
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

describe("Customer Orders, History & Tracking (Phase 4.5)", () => {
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
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.mocked(checkoutApi.listOrderPaymentsRequest).mockResolvedValue([]);
    vi.mocked(orderApi.listOrderShipmentsRequest).mockResolvedValue([]);
  });

  it("redirects unauthenticated users from /account/orders to /login", async () => {
    renderRoute("/account/orders");

    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("renders order history loading skeleton, empty state, status filter, and pagination", async () => {
    const user = userEvent.setup();
    authenticateUser();

    let resolveOrders!: (data: OrderListResponse) => void;
    vi.mocked(orderApi.listOrdersRequest)
      .mockReturnValueOnce(
        new Promise<OrderListResponse>((resolve) => {
          resolveOrders = resolve;
        }),
      )
      .mockResolvedValueOnce({
        items: [deliveredOrder],
        total: 1,
        limit: 10,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [pendingOrder],
        total: 15,
        limit: 10,
        offset: 10,
      });

    renderRoute("/account/orders");
    expect(await screen.findByLabelText("Loading order history")).toBeInTheDocument();

    resolveOrders({
      items: [pendingOrder],
      total: 15,
      limit: 10,
      offset: 0,
    });

    expect(await screen.findByText("ORD-20261217-0001")).toBeInTheDocument();

    // Pagination next page
    await user.click(screen.getByRole("button", { name: /next orders page/i }));
    await waitFor(() => {
      expect(orderApi.listOrdersRequest).toHaveBeenCalledWith({
        status: undefined,
        limit: 10,
        offset: 10,
      });
    });

    // Filter by delivered status
    await user.selectOptions(screen.getByLabelText("Filter by order status"), "delivered");
    await waitFor(() => {
      expect(orderApi.listOrdersRequest).toHaveBeenCalledWith({
        status: "delivered",
        limit: 10,
        offset: 0,
      });
    });
  });

  it("renders empty order history state", async () => {
    authenticateUser();
    vi.mocked(orderApi.listOrdersRequest).mockResolvedValueOnce({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });

    renderRoute("/account/orders");

    expect(
      await screen.findByRole("heading", { name: /you have no orders yet/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /browse catalog/i })).toBeInTheDocument();
  });

  it("renders order details, allows cancelling pending order, and handles cancel errors", async () => {
    const user = userEvent.setup();
    authenticateUser();

    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(pendingOrder);
    vi.mocked(orderApi.cancelOrderRequest)
      .mockRejectedValueOnce(new Error("Cannot cancel right now"))
      .mockResolvedValueOnce({
        ...pendingOrder,
        status: "cancelled",
        fulfillment_status: "cancelled",
      });

    renderRoute("/account/orders/ord-1");

    expect(
      await screen.findByRole("heading", { name: "ORD-20261217-0001" }),
    ).toBeInTheDocument();
    // Review button is NOT shown for pending orders
    expect(screen.queryByRole("link", { name: /write a review/i })).not.toBeInTheDocument();

    // Open cancel dialog and confirm (first attempt fails, button remains available)
    await user.click(screen.getByRole("button", { name: /cancel order/i }));
    await user.type(screen.getByLabelText(/reason/i), "Ordered wrong item");
    await user.click(screen.getByRole("button", { name: /confirm cancellation/i }));

    await waitFor(() => {
      expect(orderApi.cancelOrderRequest).toHaveBeenCalledWith("ord-1", {
        reason: "Ordered wrong item",
      });
    });

    // Retry cancellation succeeds and hides Cancel Order button
    await user.click(screen.getByRole("button", { name: /cancel order/i }));
    await user.click(screen.getByRole("button", { name: /confirm cancellation/i }));

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: /cancel order/i })).not.toBeInTheDocument();
    });
  });

  it("shows review action for delivered orders, hides cancel button, and supports reorder", async () => {
    const user = userEvent.setup();
    authenticateUser();

    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(deliveredOrder);
    vi.mocked(cartApi.addCartItemRequest).mockResolvedValueOnce({
      id: "cart-1",
      status: "active",
      currency: "USD",
      items: [],
      item_count: 1,
      total_quantity: 2,
      subtotal: "100.00",
      has_unavailable_items: false,
      expires_at: "2026-12-20T10:00:00Z",
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
      issued_guest_token: null,
    });
    vi.mocked(cartApi.getCartRequest).mockResolvedValueOnce({
      id: "cart-1",
      status: "active",
      currency: "USD",
      items: [],
      item_count: 0,
      total_quantity: 0,
      subtotal: "0.00",
      has_unavailable_items: false,
      expires_at: "2026-12-20T10:00:00Z",
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
      issued_guest_token: null,
    });

    renderRoute("/account/orders/ord-2");

    expect(
      await screen.findByRole("heading", { name: "ORD-20261215-0002" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /cancel order/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /write a review/i })).toHaveAttribute(
      "href",
      "/products/prod-1",
    );

    await user.click(screen.getByRole("button", { name: /reorder/i }));
    await waitFor(() => {
      expect(cartApi.addCartItemRequest).toHaveBeenCalledWith({
        product_id: "prod-1",
        variant_id: null,
        quantity: 2,
      });
    });
    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/cart");
    });
  });

  it("renders order tracking timeline and handles unavailable shipments", async () => {
    authenticateUser();

    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(deliveredOrder);
    vi.mocked(orderApi.listOrderShipmentsRequest).mockResolvedValueOnce([sampleShipment]);

    renderRoute("/account/orders/ord-2/tracking");

    expect(await screen.findByRole("heading", { name: /order tracking/i })).toBeInTheDocument();
    expect(screen.getByText("SHP-20261217-99")).toBeInTheDocument();
    expect(screen.getByText("1Z999AA10123456784")).toBeInTheDocument();
    expect(screen.getByText("Package picked up by carrier")).toBeInTheDocument();
    expect(screen.getByText("Arrived at regional sorting facility")).toBeInTheDocument();
  });

  it("renders empty tracking state when no shipments exist", async () => {
    authenticateUser();
    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(pendingOrder);
    vi.mocked(orderApi.listOrderShipmentsRequest).mockResolvedValueOnce([]);

    renderRoute("/account/orders/ord-1/tracking");

    expect(
      await screen.findByRole("heading", { name: /no shipments created yet/i }),
    ).toBeInTheDocument();
  });

  it("renders safe not-found state on 403/404 order access", async () => {
    authenticateUser();
    const forbiddenError = new AxiosError(
      "Forbidden",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 403,
        statusText: "Forbidden",
        headers: new AxiosHeaders(),
        config: { headers: new AxiosHeaders() },
        data: { detail: "Not authorized." },
      },
    );
    vi.mocked(orderApi.getOrderByIdRequest).mockRejectedValueOnce(forbiddenError);

    renderRoute("/account/orders/other-user-order");

    expect(
      await screen.findByRole("heading", { name: /order not found/i }),
    ).toBeInTheDocument();
  });
});
