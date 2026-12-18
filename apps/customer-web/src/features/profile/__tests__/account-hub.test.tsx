import * as React from "react";
import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import { addressesApi } from "@/features/addresses/api/addresses-api";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import { supportApi } from "@/features/support/api/support-api";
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
  changePasswordRequest: vi.fn(),
  deleteAccountRequest: vi.fn(),
}));

vi.mock("@/features/addresses/api/addresses-api", () => ({
  addressesApi: {
    listAddresses: vi.fn(),
    createAddress: vi.fn(),
    updateAddress: vi.fn(),
    setDefaultShipping: vi.fn(),
    deleteAddress: vi.fn(),
  },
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

vi.mock("@/features/support/api/support-api", () => ({
  supportApi: {
    listTickets: vi.fn(),
    getTicket: vi.fn(),
    createTicket: vi.fn(),
    replyToTicket: vi.fn(),
  },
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

  it("renders saved addresses and allows adding a new address", async () => {
    const user = userEvent.setup();
    const savedAddress = {
      id: "addr-1",
      user_id: "user-1",
      label: "Home",
      full_name: "Asha Patel",
      phone_number: "+14155550199",
      line1: "100 Market St",
      line2: null,
      city: "San Francisco",
      state: "CA",
      postal_code: "94105",
      country: "US",
      is_default_shipping: true,
      is_default_billing: false,
      created_at: "2026-12-18T10:00:00Z",
      updated_at: "2026-12-18T10:00:00Z",
    };

    vi.mocked(addressesApi.listAddresses).mockResolvedValue({
      items: [savedAddress],
      total: 1,
    });
    vi.mocked(addressesApi.createAddress).mockResolvedValue({
      ...savedAddress,
      id: "addr-2",
      label: "Work",
      line1: "200 Mission St",
    });

    authenticateUser();
    renderRoute("/account/addresses");

    expect(
      await screen.findByRole("heading", { name: /address book/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("100 Market St")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /add address/i }));
    await user.type(screen.getByLabelText(/full name/i), "Asha Patel");
    await user.type(screen.getByLabelText(/address line 1/i), "200 Mission St");
    await user.type(screen.getByLabelText(/^city$/i), "San Francisco");
    await user.type(screen.getByLabelText(/^state/i), "CA");
    await user.type(screen.getByLabelText(/postal code/i), "94105");
    await user.click(screen.getByRole("button", { name: /save address/i }));

    await waitFor(() => {
      expect(addressesApi.createAddress).toHaveBeenCalledWith(
        expect.objectContaining({
          full_name: "Asha Patel",
          line1: "200 Mission St",
          city: "San Francisco",
          state: "CA",
          postal_code: "94105",
        }),
      );
    });
  });

  it("renders account settings, password change, account deletion, and logout-all", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(authApi.logoutAllRequest).mockResolvedValueOnce({
      message: "All active sessions have been revoked.",
    });
    vi.mocked(authApi.changePasswordRequest).mockResolvedValueOnce({
      message: "Password updated successfully.",
    });

    renderRoute("/account/settings");

    expect(
      await screen.findByRole("heading", { name: /account settings & security/i }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/^current password$/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /delete account/i })).toBeInTheDocument();

    await user.type(screen.getByLabelText(/^current password$/i), "OldStr0ng!Pass#2026");
    await user.type(screen.getByLabelText(/^new password$/i), "NewStr0ng!Pass#2026");
    await user.type(screen.getByLabelText(/confirm new password/i), "NewStr0ng!Pass#2026");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    await waitFor(() => {
      expect(authApi.changePasswordRequest).toHaveBeenCalledWith({
        current_password: "OldStr0ng!Pass#2026",
        new_password: "NewStr0ng!Pass#2026",
      });
    });
  });

  it("renders support tickets and allows creating a new ticket when authenticated", async () => {
    renderRoute("/account/support");
    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();

    const existingTicket = {
      id: "11111111-1111-1111-1111-111111111111",
      ticket_number: "TKT-AAA111",
      user_id: "user-1",
      assigned_agent_id: null,
      order_reference: "ORD-2026-1001",
      category: "order_issue",
      subject: "Missing item in box",
      description: "Only one item arrived in the parcel.",
      status: "open" as const,
      priority: "normal" as const,
      created_at: "2026-12-18T10:00:00Z",
      updated_at: "2026-12-18T10:00:00Z",
      messages: [
        {
          id: "msg-1",
          ticket_id: "11111111-1111-1111-1111-111111111111",
          sender_id: "user-1",
          sender_role: "customer",
          body: "Only one item arrived in the parcel.",
          created_at: "2026-12-18T10:00:00Z",
        },
      ],
    };
    const createdTicket = {
      ...existingTicket,
      id: "22222222-2222-2222-2222-222222222222",
      ticket_number: "TKT-BBB222",
      subject: "Need invoice copy",
      description: "Please send PDF invoice for my order.",
      messages: [
        {
          id: "msg-2",
          ticket_id: "22222222-2222-2222-2222-222222222222",
          sender_id: "user-1",
          sender_role: "customer",
          body: "Please send PDF invoice for my order.",
          created_at: "2026-12-18T10:05:00Z",
        },
      ],
    };

    vi.mocked(supportApi.listTickets).mockResolvedValue({
      items: [existingTicket],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.mocked(supportApi.getTicket).mockResolvedValue(existingTicket);
    vi.mocked(supportApi.createTicket).mockResolvedValue(createdTicket);

    authenticateUser();
    const user = userEvent.setup();
    renderRoute("/account/support");

    expect(
      await screen.findByRole("heading", { name: /support tickets/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("TKT-AAA111")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Missing item in box").length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: /new ticket/i }));
    await user.type(screen.getByLabelText(/subject/i), "Need invoice copy");
    await user.type(
      screen.getByLabelText(/description/i),
      "Please send PDF invoice for my order.",
    );
    await user.click(screen.getByRole("button", { name: /submit ticket/i }));

    await waitFor(() => {
      expect(supportApi.createTicket).toHaveBeenCalledWith(
        expect.objectContaining({
          subject: "Need invoice copy",
          description: "Please send PDF invoice for my order.",
        }),
      );
    });
  });
});
