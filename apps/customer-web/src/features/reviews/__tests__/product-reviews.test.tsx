import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import * as categoryApi from "@/features/categories/api/category.api";
import * as productApi from "@/features/products/api/product.api";
import type { Product, PublicReview } from "@/features/products/types/product.types";
import * as reviewsApi from "@/features/reviews/api/reviews-api";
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

vi.mock("@/features/categories/api/category.api", () => ({
  listCategoriesRequest: vi.fn().mockResolvedValue([]),
  getCategoryTreeRequest: vi.fn().mockResolvedValue([]),
  getCategoryRequest: vi.fn(),
}));

vi.mock("@/features/products/api/product.api", () => ({
  listProductsRequest: vi.fn(),
  getProductByIdRequest: vi.fn(),
  getProductBySlugRequest: vi.fn(),
  listProductReviewsRequest: vi.fn(),
  getProductRatingSummaryRequest: vi.fn(),
}));

vi.mock("@/features/reviews/api/reviews-api", () => ({
  submitProductReviewRequest: vi.fn(),
  voteReviewRequest: vi.fn(),
  reportReviewRequest: vi.fn(),
}));

const sampleProduct: Product = {
  id: "prod-1",
  name: "USB-C Hub",
  slug: "usb-c-hub",
  description: "Multiport USB-C hub.",
  short_description: "7-in-1 hub",
  sku: "HUB-01",
  brand: "PortTech",
  base_price: "50.00",
  sale_price: null,
  currency: "USD",
  status: "active",
  is_featured: false,
  is_active: true,
  metadata: {},
  category_ids: [],
  images: [],
  variants: [],
  average_rating: "5.00",
  review_count: 1,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  created_by: null,
  updated_by: null,
};

const sampleReview: PublicReview = {
  id: "rev-1",
  product_id: "prod-1",
  rating: 5,
  title: "Reliable everyday hub",
  comment: "Works seamlessly with my laptop.",
  is_verified_purchase: true,
  helpful_count: 4,
  unhelpful_count: 0,
  images: [],
  created_at: "2026-12-10T10:00:00Z",
  updated_at: "2026-12-10T10:00:00Z",
};

function TestRoutes(): JSX.Element | null {
  return useRoutes(appRoutes);
}

function renderProductPage(productId = "prod-1"): void {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[`/products/${productId}`]}>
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
}

describe("Product Reviews, Voting & Reporting (Phase 4.6)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(categoryApi.listCategoriesRequest).mockResolvedValue([]);
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 0,
      total_quantity: 0,
      subtotal: "0.00",
      has_unavailable_items: false,
    });
    vi.mocked(productApi.getProductByIdRequest).mockResolvedValue(sampleProduct);
    vi.mocked(productApi.getProductRatingSummaryRequest).mockResolvedValue({
      product_id: "prod-1",
      average_rating: "5.00",
      total_reviews: 1,
      verified_purchase_count: 1,
      five_star_count: 1,
      four_star_count: 0,
      three_star_count: 0,
      two_star_count: 0,
      one_star_count: 0,
      five_star_pct: "100.0",
      four_star_pct: "0.0",
      three_star_pct: "0.0",
      two_star_pct: "0.0",
      one_star_pct: "0.0",
    });
  });

  it("renders empty review state when no approved reviews exist", async () => {
    vi.mocked(productApi.listProductReviewsRequest).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      total_pages: 0,
    });

    renderProductPage();

    expect(
      await screen.findByText(/there are no approved reviews for this product yet/i),
    ).toBeInTheDocument();
  });

  it("validates and submits a review showing pending moderation state", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(productApi.listProductReviewsRequest).mockResolvedValue({
      items: [sampleReview],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
    });
    vi.mocked(reviewsApi.submitProductReviewRequest).mockResolvedValueOnce({
      ...sampleReview,
      id: "rev-2",
      user_id: "user-1",
      order_item_id: "oi-1",
      moderation_status: "pending",
      is_visible: false,
    });

    renderProductPage();

    const writeBtn = await screen.findByRole("button", { name: /write a review/i });
    await user.click(writeBtn);

    // Validation check with empty fields
    await user.click(screen.getByRole("button", { name: /submit review/i }));
    expect(
      await screen.findByText(/title must be at least 2 characters/i),
    ).toBeInTheDocument();

    // Fill valid review and submit
    await user.type(screen.getByLabelText(/review title/i), "Great quality");
    await user.type(screen.getByLabelText(/^review$/i), "Works great every day.");
    await user.click(screen.getByRole("button", { name: /submit review/i }));

    await waitFor(() => {
      expect(reviewsApi.submitProductReviewRequest).toHaveBeenCalledWith("prod-1", {
        rating: 5,
        title: "Great quality",
        comment: "Works great every day.",
      });
    });

    expect(
      await screen.findByText(/review submitted — pending moderation/i),
    ).toBeInTheDocument();
  });

  it("supports helpful voting and reporting a review", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(productApi.listProductReviewsRequest).mockResolvedValue({
      items: [sampleReview],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
    });
    vi.mocked(reviewsApi.voteReviewRequest).mockResolvedValueOnce({
      ...sampleReview,
      helpful_count: 5,
    });
    vi.mocked(reviewsApi.reportReviewRequest).mockResolvedValueOnce({
      id: "rep-1",
      review_id: "rev-1",
      reported_by: "user-1",
      reason: "spam",
      description: "Promotional link",
      status: "pending",
      created_at: "2026-12-17T10:00:00Z",
    });

    renderProductPage();

    expect(await screen.findByText("Verified Purchase")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /mark review helpful/i }));
    await waitFor(() => {
      expect(reviewsApi.voteReviewRequest).toHaveBeenCalledWith("rev-1", {
        vote_type: "helpful",
      });
    });

    await user.click(screen.getByRole("button", { name: /report review/i }));
    await user.type(screen.getByLabelText(/details/i), "Promotional link");
    await user.click(screen.getByRole("button", { name: /submit report/i }));

    await waitFor(() => {
      expect(reviewsApi.reportReviewRequest).toHaveBeenCalledWith("rev-1", {
        reason: "spam",
        description: "Promotional link",
      });
    });
  });
});
