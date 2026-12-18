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

describe("Account Hub, Profile, Addresses, Settings & Support (Phase 4.8)", () => {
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

  it("renders account sidebar navigation and updates profile with validation", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(authApi.updateMeRequest).mockResolvedValueOnce({
      id: "user-1",
      email: "asha@example.com",
      first_name: "Asha",
      last_name: "Rao",
      phone_number: "+14155550199",
      is_active: true,
      is_verified: true,
      roles: ["customer"],
      permissions: [],
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-17T10:00:00Z",
    });

    renderRoute("/account/profile");

    expect(
      await screen.findByRole("heading", { name: /customer profile/i }),
    ).toBeInTheDocument();

    const accountNav = screen.getByRole("complementary", { name: /account navigation/i });
    expect(accountNav).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^addresses$/i })).toHaveAttribute(
      "href",
      "/account/addresses",
    );
    expect(screen.getByRole("link", { name: /^settings$/i })).toHaveAttribute(
      "href",
      "/account/settings",
    );
    expect(screen.getByRole("link", { name: /^support$/i })).toHaveAttribute(
      "href",
      "/account/support",
    );

    const lastNameInput = screen.getByLabelText(/last name/i);
    await user.clear(lastNameInput);
    await user.type(lastNameInput, "Rao");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(authApi.updateMeRequest).toHaveBeenCalledWith({
        first_name: "Asha",
        last_name: "Rao",
        phone_number: "+14155550199",
      });
    });
  }, 15_000);

  it("renders honest address book unavailable state", async () => {
    authenticateUser();
    renderRoute("/account/addresses");

    expect(
      await screen.findByRole("heading", { name: /address book/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/saved address book api is not yet available/i),
    ).toBeInTheDocument();
  });

  it("renders account settings and supports session logout and logout-all", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(authApi.logoutAllRequest).mockResolvedValueOnce({
      message: "All active sessions have been revoked.",
    });

    renderRoute("/account/settings");

    expect(
      await screen.findByRole("heading", { name: /account settings & security/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/in-session password change is not yet exposed/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/self-service account deletion is not supported/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /sign out all devices/i }));
    await user.click(screen.getByRole("button", { name: /confirm sign out/i }));

    await waitFor(() => {
      expect(authApi.logoutAllRequest).toHaveBeenCalledTimes(1);
    });
    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
    });
  });

  it("renders support tickets unavailable state and redirects unauthenticated users", async () => {
    renderRoute("/account/support");
    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();

    authenticateUser();
    renderRoute("/account/support");

    expect(
      await screen.findByRole("heading", { name: /support tickets/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/support ticket api is not yet enabled/i),
    ).toBeInTheDocument();
  });
});
