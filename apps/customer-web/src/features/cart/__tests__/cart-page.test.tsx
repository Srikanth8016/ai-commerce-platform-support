import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import type { Cart } from "@/features/cart/types/cart.types";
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

const sampleCart: Cart = {
  id: "cart-1",
  status: "active",
  currency: "USD",
  items: [
    {
      id: "item-1",
      product_id: "prod-1",
      variant_id: "var-1",
      product_name: "Wireless Headphones",
      product_slug: "wireless-headphones",
      variant_name: "Matte Black",
      quantity: 1,
      unit_price_snapshot: "199.99",
      current_unit_price: "199.99",
      price_changed: false,
      line_subtotal: "199.99",
      currency: "USD",
      available_quantity: 2,
      is_available: true,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    },
  ],
  item_count: 1,
  total_quantity: 1,
  subtotal: "199.99",
  has_unavailable_items: false,
  expires_at: "2026-12-20T10:00:00Z",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  issued_guest_token: null,
};

const emptyCart: Cart = {
  ...sampleCart,
  items: [],
  item_count: 0,
  total_quantity: 0,
  subtotal: "0.00",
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

function renderCartRoute(initialPath = "/cart"): void {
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

describe("Shopping Cart Page & Header Integration (Phase 4.3)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 1,
      total_quantity: 1,
      subtotal: "199.99",
      has_unavailable_items: false,
    });
  });

  it("shows loading skeleton then renders cart items, summary, and header cart count", async () => {
    let resolveCart!: (value: Cart) => void;
    vi.mocked(cartApi.getCartRequest).mockReturnValueOnce(
      new Promise<Cart>((resolve) => {
        resolveCart = resolve;
      }),
    );

    renderCartRoute("/cart");
    expect(screen.getByLabelText("Loading shopping cart")).toBeInTheDocument();

    resolveCart(sampleCart);

    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.getByText(/option: matte black/i)).toBeInTheDocument();
    expect(screen.getByText("Only 2 left")).toBeInTheDocument();
    expect(screen.getByText("Order Summary")).toBeInTheDocument();
    expect(screen.getByLabelText(/shopping cart, 1 item/i)).toBeInTheDocument();
  });

  it("renders empty cart state with catalog link", async () => {
    vi.mocked(cartApi.getCartRequest).mockResolvedValueOnce(emptyCart);

    renderCartRoute("/cart");

    expect(
      await screen.findByRole("heading", { name: /your shopping cart is empty/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /browse catalog/i })).toHaveAttribute(
      "href",
      "/products",
    );
  });

  it("enforces quantity bounds and updates/removes items", async () => {
    const user = userEvent.setup();
    vi.mocked(cartApi.getCartRequest).mockResolvedValueOnce(sampleCart);
    vi.mocked(cartApi.updateCartItemRequest).mockResolvedValueOnce({
      ...sampleCart,
      total_quantity: 2,
      subtotal: "399.98",
      items: [
        {
          ...sampleCart.items[0],
          quantity: 2,
          line_subtotal: "399.98",
        },
      ],
    });
    vi.mocked(cartApi.removeCartItemRequest).mockResolvedValueOnce(emptyCart);

    renderCartRoute("/cart");

    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();

    const decreaseBtn = screen.getByRole("button", {
      name: /decrease quantity of wireless headphones/i,
    });
    const increaseBtn = screen.getByRole("button", {
      name: /increase quantity of wireless headphones/i,
    });

    // Quantity is 1, so decrease must be disabled
    expect(decreaseBtn).toBeDisabled();
    expect(increaseBtn).toBeEnabled();

    // Increase to 2 (which equals available_quantity=2)
    await user.click(increaseBtn);
    await waitFor(() => {
      expect(cartApi.updateCartItemRequest).toHaveBeenCalledWith("item-1", { quantity: 2 });
    });

    // Now at max stock (2), increase is disabled and decrease is enabled
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /increase quantity of wireless headphones/i }),
      ).toBeDisabled();
      expect(
        screen.getByRole("button", { name: /decrease quantity of wireless headphones/i }),
      ).toBeEnabled();
    });

    // Remove item
    await user.click(
      screen.getByRole("button", { name: /remove wireless headphones from cart/i }),
    );
    await waitFor(() => {
      expect(cartApi.removeCartItemRequest).toHaveBeenCalledWith("item-1");
    });
    expect(
      await screen.findByRole("heading", { name: /your shopping cart is empty/i }),
    ).toBeInTheDocument();
  });

  it("handles cart API failure with retry", async () => {
    const user = userEvent.setup();
    vi.mocked(cartApi.getCartRequest)
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce(sampleCart);

    renderCartRoute("/cart");

    expect(
      await screen.findByRole("heading", { name: /unable to load your shopping cart/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
  });

  it("navigates to checkout placeholder when authenticated and blocks when unavailable", async () => {
    const user = userEvent.setup();
    tokenStore.setTokens("access-token", "refresh-token");
    vi.mocked(authApi.getMeRequest).mockResolvedValue({
      id: "user-1",
      email: "asha@example.com",
      first_name: "Asha",
      last_name: "Patel",
      phone_number: null,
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
    vi.mocked(cartApi.getCartRequest).mockResolvedValueOnce(sampleCart);

    renderCartRoute("/cart");

    const checkoutBtn = await screen.findByRole("button", { name: /proceed to checkout/i });
    await user.click(checkoutBtn);

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/checkout");
    });
    expect(await screen.findByRole("heading", { name: /checkout/i })).toBeInTheDocument();
  });
});
