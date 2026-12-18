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
import * as wishlistApi from "@/features/wishlist/api/wishlist.api";
import type { Wishlist } from "@/features/wishlist/types/wishlist.types";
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

const sampleWishlist: Wishlist = {
  id: "wl-1",
  name: "Saved Items",
  is_default: true,
  item_count: 1,
  items: [
    {
      id: "wl-item-1",
      wishlist_id: "wl-1",
      product_id: "prod-55",
      variant_id: "var-55",
      product_name: "Ergonomic Desk Lamp",
      product_slug: "ergonomic-desk-lamp",
      variant_name: "Warm White",
      current_unit_price: "79.00",
      currency: "USD",
      is_product_active: true,
      available_quantity: 5,
      is_in_stock: true,
      created_at: "2026-12-01T10:00:00Z",
    },
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const emptyWishlist: Wishlist = {
  ...sampleWishlist,
  item_count: 0,
  items: [],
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

function renderWishlistRoute(initialPath = "/wishlist"): void {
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

function authenticateTestUser(): void {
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
}

describe("Wishlist Page & Header Integration (Phase 4.3)", () => {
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
  });

  it("redirects unauthenticated users from /wishlist to /login", async () => {
    renderWishlistRoute("/wishlist");

    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("shows loading skeleton then renders saved items and header wishlist count", async () => {
    authenticateTestUser();
    let resolveWishlist!: (value: Wishlist) => void;
    vi.mocked(wishlistApi.getDefaultWishlistRequest).mockReturnValueOnce(
      new Promise<Wishlist>((resolve) => {
        resolveWishlist = resolve;
      }),
    );

    renderWishlistRoute("/wishlist");
    expect(await screen.findByLabelText("Loading wishlist")).toBeInTheDocument();

    resolveWishlist(sampleWishlist);

    expect(await screen.findByText("Ergonomic Desk Lamp")).toBeInTheDocument();
    expect(screen.getByText(/option: warm white/i)).toBeInTheDocument();
    expect(screen.getByText("In stock (5)")).toBeInTheDocument();
    expect(screen.getByLabelText(/wishlist, 1 item/i)).toBeInTheDocument();
  });

  it("adds item to cart from wishlist and removes item from wishlist", async () => {
    const user = userEvent.setup();
    authenticateTestUser();
    vi.mocked(wishlistApi.getDefaultWishlistRequest).mockResolvedValue(sampleWishlist);
    vi.mocked(cartApi.addCartItemRequest).mockResolvedValueOnce({
      id: "cart-1",
      status: "active",
      currency: "USD",
      items: [],
      item_count: 1,
      total_quantity: 1,
      subtotal: "79.00",
      has_unavailable_items: false,
      expires_at: "2026-12-20T10:00:00Z",
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
      issued_guest_token: null,
    });
    vi.mocked(wishlistApi.removeWishlistItemRequest).mockResolvedValueOnce(emptyWishlist);

    renderWishlistRoute("/wishlist");

    expect(await screen.findByText("Ergonomic Desk Lamp")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /add to cart/i }));
    await waitFor(() => {
      expect(cartApi.addCartItemRequest).toHaveBeenCalledWith({
        product_id: "prod-55",
        variant_id: "var-55",
        quantity: 1,
      });
    });

    vi.mocked(wishlistApi.getDefaultWishlistRequest).mockResolvedValue(emptyWishlist);
    await user.click(
      screen.getByRole("button", { name: /remove ergonomic desk lamp from wishlist/i }),
    );
    await waitFor(() => {
      expect(wishlistApi.removeWishlistItemRequest).toHaveBeenCalledWith("wl-item-1");
    });

    expect(
      await screen.findByRole("heading", { name: /your wishlist is empty/i }),
    ).toBeInTheDocument();
  });

  it("handles wishlist API failure with retry", async () => {
    const user = userEvent.setup();
    authenticateTestUser();
    vi.mocked(wishlistApi.getDefaultWishlistRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce(emptyWishlist);

    renderWishlistRoute("/wishlist");

    expect(
      await screen.findByRole("heading", { name: /unable to load your wishlist/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(
      await screen.findByRole("heading", { name: /your wishlist is empty/i }),
    ).toBeInTheDocument();
  });
});
