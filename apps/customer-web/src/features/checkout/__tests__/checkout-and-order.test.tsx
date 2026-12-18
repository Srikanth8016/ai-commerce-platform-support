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
import type { Cart } from "@/features/cart/types/cart.types";
import * as checkoutApi from "@/features/checkout/api/checkout.api";
import type { PaymentResponse } from "@/features/checkout/types/payment.types";
import * as orderApi from "@/features/orders/api/order.api";
import type { Order } from "@/features/orders/types/order.types";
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
}));

const sampleCart: Cart = {
  id: "cart-1",
  status: "active",
  currency: "USD",
  items: [
    {
      id: "item-1",
      product_id: "prod-1",
      variant_id: null,
      product_name: "Mechanical Keyboard",
      product_slug: "mechanical-keyboard",
      variant_name: null,
      quantity: 2,
      unit_price_snapshot: "120.00",
      current_unit_price: "120.00",
      price_changed: false,
      line_subtotal: "240.00",
      currency: "USD",
      available_quantity: 10,
      is_available: true,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    },
  ],
  item_count: 1,
  total_quantity: 2,
  subtotal: "240.00",
  has_unavailable_items: false,
  expires_at: "2026-12-20T10:00:00Z",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  issued_guest_token: null,
};

const baseOrder: Order = {
  id: "ord-123",
  order_number: "ORD-20261217-ABCD1234",
  user_id: "user-1",
  status: "pending",
  payment_status: "pending",
  fulfillment_status: "unfulfilled",
  currency: "USD",
  subtotal: "240.00",
  discount_amount: "0.00",
  tax_amount: "19.20",
  shipping_amount: "24.99",
  total_amount: "284.19",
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
  shipping_method: "express",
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
      product_name_snapshot: "Mechanical Keyboard",
      sku_snapshot: "MK-100",
      variant_name_snapshot: null,
      unit_price: "120.00",
      quantity: 2,
      line_subtotal: "240.00",
      currency: "USD",
      product_metadata_snapshot: {},
      created_at: "2026-12-17T10:00:00Z",
    },
  ],
};

const paidOrder: Order = {
  ...baseOrder,
  status: "confirmed",
  payment_status: "paid",
};

const samplePayment: PaymentResponse = {
  id: "pay-1",
  order_id: "ord-123",
  user_id: "user-1",
  provider: "sandbox",
  provider_payment_id: "sp_123",
  provider_order_id: null,
  amount: "284.19",
  refunded_amount: "0.00",
  currency: "USD",
  status: "captured",
  payment_method_type: "card",
  client_token: null,
  failure_code: null,
  failure_message: null,
  authorized_at: "2026-12-17T10:00:01Z",
  captured_at: "2026-12-17T10:00:02Z",
  failed_at: null,
  created_at: "2026-12-17T10:00:00Z",
  updated_at: "2026-12-17T10:00:02Z",
  transactions: [],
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

async function fillAddressForm(user: ReturnType<typeof userEvent.setup>): Promise<void> {
  await user.type(screen.getByLabelText(/street address/i), "123 Market St");
  await user.type(screen.getByLabelText(/^city$/i), "San Francisco");
  await user.type(screen.getByLabelText(/state \/ province/i), "CA");
  await user.type(screen.getByLabelText(/postal code/i), "94105");
}

describe("Checkout & Order Confirmation (Phase 4.4)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 1,
      total_quantity: 2,
      subtotal: "240.00",
      has_unavailable_items: false,
    });
    vi.mocked(cartApi.getCartRequest).mockResolvedValue(sampleCart);
  });

  it("redirects unauthenticated users from /checkout to /login", async () => {
    renderRoute("/checkout");

    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("validates required delivery address fields before submission", async () => {
    const user = userEvent.setup();
    authenticateUser();

    renderRoute("/checkout");

    expect(await screen.findByRole("heading", { name: /^checkout$/i })).toBeInTheDocument();
    expect(screen.getByText("Mechanical Keyboard")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /place order/i }));

    expect(await screen.findByText(/street address is required/i)).toBeInTheDocument();
    expect(screen.getByText(/city is required/i)).toBeInTheDocument();
    expect(checkoutApi.checkoutOrderRequest).not.toHaveBeenCalled();
  });

  it("places order with sandbox payment, prevents duplicate submit, invalidates cart, and shows confirmed order", async () => {
    const user = userEvent.setup();
    authenticateUser();

    let resolveCheckout!: (order: Order) => void;
    vi.mocked(checkoutApi.checkoutOrderRequest).mockReturnValueOnce(
      new Promise<Order>((resolve) => {
        resolveCheckout = resolve;
      }),
    );
    vi.mocked(checkoutApi.createPaymentIntentRequest).mockResolvedValueOnce({
      ...samplePayment,
      status: "pending",
    });
    vi.mocked(checkoutApi.authorizePaymentRequest).mockResolvedValueOnce({
      ...samplePayment,
      status: "authorized",
    });
    vi.mocked(checkoutApi.capturePaymentRequest).mockResolvedValueOnce(samplePayment);
    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValue(paidOrder);
    vi.mocked(checkoutApi.listOrderPaymentsRequest).mockResolvedValue([samplePayment]);

    renderRoute("/checkout");
    expect(await screen.findByRole("heading", { name: /^checkout$/i })).toBeInTheDocument();

    await fillAddressForm(user);
    await user.click(screen.getByRole("radio", { name: /express shipping/i }));

    const submitBtn = screen.getByRole("button", { name: /place order/i });
    await user.click(submitBtn);

    // Button disables while request is in flight (prevents duplicate submissions)
    expect(screen.getByRole("button", { name: /placing order/i })).toBeDisabled();
    expect(checkoutApi.checkoutOrderRequest).toHaveBeenCalledTimes(1);

    resolveCheckout(baseOrder);

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/orders/ord-123");
    });

    expect(
      await screen.findByRole("heading", { name: /order confirmed & paid/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("ORD-20261217-ABCD1234")).toBeInTheDocument();
    expect(screen.getAllByText("$284.19").length).toBeGreaterThanOrEqual(1);
    // Cart summary was invalidated after order creation
    expect(vi.mocked(cartApi.getCartSummaryRequest).mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it("places order in pending payment state when pay_later is selected", async () => {
    const user = userEvent.setup();
    authenticateUser();

    vi.mocked(checkoutApi.checkoutOrderRequest).mockResolvedValueOnce(baseOrder);
    vi.mocked(orderApi.getOrderByIdRequest).mockResolvedValueOnce(baseOrder);
    vi.mocked(checkoutApi.listOrderPaymentsRequest).mockResolvedValueOnce([]);

    renderRoute("/checkout");
    expect(await screen.findByRole("heading", { name: /^checkout$/i })).toBeInTheDocument();

    await fillAddressForm(user);
    await user.click(screen.getByRole("radio", { name: /place order now, pay later/i }));
    await user.click(screen.getByRole("button", { name: /place order/i }));

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/orders/ord-123");
    });

    expect(
      await screen.findByRole("heading", { name: /order placed — payment pending/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /complete payment/i })).toBeInTheDocument();
    expect(checkoutApi.createPaymentIntentRequest).not.toHaveBeenCalled();
  });

  it("displays backend insufficient stock / cart error when checkout fails", async () => {
    const user = userEvent.setup();
    authenticateUser();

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
        data: { detail: "Insufficient stock for 'Mechanical Keyboard'." },
      },
    );
    vi.mocked(checkoutApi.checkoutOrderRequest).mockRejectedValueOnce(conflictError);

    renderRoute("/checkout");
    expect(await screen.findByRole("heading", { name: /^checkout$/i })).toBeInTheDocument();

    await fillAddressForm(user);
    await user.click(screen.getByRole("button", { name: /place order/i }));

    expect(
      await screen.findByText(
        /insufficient stock for 'mechanical keyboard'/i,
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
  });

  it("renders order not-found state on 404 response", async () => {
    authenticateUser();
    const notFoundError = new AxiosError(
      "Not Found",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 404,
        statusText: "Not Found",
        headers: new AxiosHeaders(),
        config: { headers: new AxiosHeaders() },
        data: { detail: "Order not found." },
      },
    );
    vi.mocked(orderApi.getOrderByIdRequest).mockRejectedValueOnce(notFoundError);

    renderRoute("/orders/missing-order");

    expect(
      await screen.findByRole("heading", { name: /order not found/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back to catalog/i })).toBeInTheDocument();
  });
});
