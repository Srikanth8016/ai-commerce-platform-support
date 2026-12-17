import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import * as cartApi from "@/features/cart/api/cart.api";
import * as categoryApi from "@/features/categories/api/category.api";
import * as productApi from "@/features/products/api/product.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import { extractApiError, tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  registerRequest: vi.fn(),
  refreshTokensRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  updateMeRequest: vi.fn(),
}));

vi.mock("@/features/categories/api/category.api", () => ({
  listCategoriesRequest: vi.fn().mockResolvedValue([]),
  getCategoryTreeRequest: vi.fn().mockResolvedValue([]),
  getCategoryRequest: vi.fn(),
}));

vi.mock("@/features/products/api/product.api", () => ({
  listProductsRequest: vi.fn().mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 8,
    total_pages: 0,
  }),
  getProductByIdRequest: vi.fn(),
  getProductBySlugRequest: vi.fn(),
  listProductReviewsRequest: vi.fn(),
  getProductRatingSummaryRequest: vi.fn(),
}));

vi.mock("@/features/cart/api/cart.api", () => ({
  getCartSummaryRequest: vi.fn().mockResolvedValue({
    cart_id: "00000000-0000-0000-0000-000000000000",
    status: "active",
    currency: "USD",
    item_count: 0,
    total_quantity: 0,
    subtotal: "0.00",
    has_unavailable_items: false,
  }),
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
  getDefaultWishlistRequest: vi.fn().mockResolvedValue({
    id: "00000000-0000-0000-0000-000000000000",
    name: "Default",
    is_default: true,
    item_count: 0,
    items: [],
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  }),
  addWishlistItemRequest: vi.fn(),
  removeWishlistItemRequest: vi.fn(),
}));

const sampleUser: UserProfile = {
  id: "11111111-1111-1111-1111-111111111111",
  email: "asha@example.com",
  first_name: "Asha",
  last_name: "Patel",
  phone_number: "+14155550199",
  is_active: true,
  is_verified: true,
  roles: ["customer"],
  permissions: ["profile:read", "profile:update"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

function TestRoutes(): JSX.Element | null {
  return useRoutes(appRoutes);
}

function renderWithRoute(initialPath: string): void {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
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

describe("Customer Web Foundation & Auth", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
  });

  it("renders home page and toggles mobile navigation", async () => {
    const user = userEvent.setup();
    renderWithRoute("/home");

    expect(
      await screen.findByText(/Everyday essentials & modern gear, built for reliability/i),
    ).toBeInTheDocument();
    expect(categoryApi.listCategoriesRequest).toHaveBeenCalled();
    expect(productApi.listProductsRequest).toHaveBeenCalled();
    expect(cartApi.getCartSummaryRequest).toHaveBeenCalled();

    const menuButton = screen.getByRole("button", { name: /open navigation menu/i });
    expect(menuButton).toHaveAttribute("aria-expanded", "false");

    await user.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("navigation", { name: /mobile navigation/i })).toBeInTheDocument();
  });

  it("redirects unauthenticated users from protected /account route to /login", async () => {
    renderWithRoute("/account");

    expect(await screen.findByRole("heading", { name: /sign in to your account/i })).toBeInTheDocument();
  });

  it("restores authenticated session and redirects away from guest-only /login", async () => {
    tokenStore.setTokens("access-123", "refresh-123");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(sampleUser);

    renderWithRoute("/login");

    expect(await screen.findByRole("heading", { name: /account overview/i })).toBeInTheDocument();
    expect(screen.getByText(/asha patel/i)).toBeInTheDocument();
  });

  it("validates login form fields and handles login success & failure", async () => {
    const user = userEvent.setup();
    renderWithRoute("/login");

    await user.click(await screen.findByRole("button", { name: /^sign in$/i }));
    expect(await screen.findByText(/valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();

    vi.mocked(authApi.loginRequest).mockRejectedValueOnce(new Error("Invalid email or password."));
    await user.type(screen.getByLabelText(/email/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "WrongPass!123");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/invalid email or password/i);

    vi.mocked(authApi.loginRequest).mockResolvedValueOnce({
      access_token: "access-ok",
      refresh_token: "refresh-ok",
      token_type: "bearer",
      expires_in: 900,
    });
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(sampleUser);

    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    expect(await screen.findByRole("heading", { name: /account overview/i })).toBeInTheDocument();
  });

  it("validates registration password policy and confirm password", async () => {
    const user = userEvent.setup();
    renderWithRoute("/register");

    await user.type(await screen.findByLabelText(/first name/i), "Asha");
    await user.type(screen.getByLabelText(/last name/i), "Patel");
    await user.type(screen.getByLabelText(/^email$/i), "asha@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "weak");
    await user.type(screen.getByLabelText(/confirm password/i), "different");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(
      await screen.findByText(/password must be at least 10 characters long/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
  });

  it("signs out user and clears session", async () => {
    const user = userEvent.setup();
    tokenStore.setTokens("access-123", "refresh-123");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(sampleUser);
    vi.mocked(authApi.logoutRequest).mockResolvedValueOnce({ message: "Logged out." });

    renderWithRoute("/account");

    const signOutBtn = await screen.findByRole("button", { name: /sign out/i });
    await user.click(signOutBtn);

    await waitFor(() => {
      expect(tokenStore.getAccessToken()).toBeNull();
      expect(tokenStore.getRefreshToken()).toBeNull();
    });
  });

  it("extracts safe error messages without exposing stack traces", () => {
    const detail = extractApiError(new Error("Request failed cleanly"));
    expect(detail.message).toBe("Request failed cleanly");
  });
});
