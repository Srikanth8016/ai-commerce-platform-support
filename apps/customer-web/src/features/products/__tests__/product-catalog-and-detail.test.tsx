import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import * as categoryApi from "@/features/categories/api/category.api";
import type { Category } from "@/features/categories/types/category.types";
import * as productApi from "@/features/products/api/product.api";
import type { Product } from "@/features/products/types/product.types";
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

vi.mock("@/features/categories/api/category.api", () => ({
  listCategoriesRequest: vi.fn(),
  getCategoryTreeRequest: vi.fn(),
  getCategoryRequest: vi.fn(),
}));

vi.mock("@/features/products/api/product.api", () => ({
  listProductsRequest: vi.fn(),
  getProductByIdRequest: vi.fn(),
  getProductBySlugRequest: vi.fn(),
  listProductReviewsRequest: vi.fn(),
  getProductRatingSummaryRequest: vi.fn(),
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
}));

const sampleCategories: Category[] = [
  {
    id: "cat-1",
    name: "Audio",
    slug: "audio",
    description: "Headphones and speakers",
    parent_id: null,
    image_url: null,
    is_active: true,
    display_order: 1,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  },
];

const sampleProduct: Product = {
  id: "prod-100",
  name: "Studio Monitor Headphones",
  slug: "studio-monitor-headphones",
  description: "Detailed acoustic response for mixing and listening.",
  short_description: "Reference closed-back headphones",
  sku: "SMH-01",
  brand: "AudioTech",
  base_price: "200.00",
  sale_price: "150.00",
  currency: "USD",
  status: "active",
  is_featured: true,
  is_active: true,
  metadata: { impedance: "32 Ohm", driver: "45mm" },
  category_ids: ["cat-1"],
  images: [
    {
      id: "img-1",
      product_id: "prod-100",
      image_url: "https://cdn.example.com/headphones-1.jpg",
      alt_text: "Front view",
      display_order: 0,
      is_primary: true,
      created_at: "2026-12-01T10:00:00Z",
    },
  ],
  variants: [
    {
      id: "var-blk",
      product_id: "prod-100",
      sku: "SMH-01-BLK",
      name: "Matte Black",
      attributes: { color: "black" },
      price_override: null,
      is_active: true,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    },
  ],
  average_rating: "4.50",
  review_count: 2,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  created_by: null,
  updated_by: null,
};

function TestRoutes(): JSX.Element | null {
  return useRoutes(appRoutes);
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

describe("Product Catalog & Detail Pages (Phase 4.2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(categoryApi.listCategoriesRequest).mockResolvedValue(sampleCategories);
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

  it("renders product listing, applies filters, clears filters, sorts, and paginates", async () => {
    const user = userEvent.setup();
    vi.mocked(productApi.listProductsRequest).mockResolvedValue({
      items: [sampleProduct],
      total: 24,
      page: 1,
      page_size: 12,
      total_pages: 2,
    });

    renderRoute("/products");

    expect(await screen.findByText("Studio Monitor Headphones")).toBeInTheDocument();
    expect(screen.getByText("-25%")).toBeInTheDocument();
    expect(screen.getByText("Available")).toBeInTheDocument();

    // Apply brand & min_price filter
    await user.type(screen.getByLabelText("Brand"), "AudioTech");
    await user.type(screen.getByLabelText("Min price"), "100");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    await waitFor(() => {
      expect(productApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          brand: "AudioTech",
          min_price: "100",
          page: 1,
        }),
      );
    });

    // Sort by price ascending
    await user.selectOptions(screen.getByLabelText("Sort products"), "base_price:asc");
    await waitFor(() => {
      expect(productApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          sort_by: "base_price",
          sort_order: "asc",
        }),
      );
    });

    // Pagination next page
    const prevBtn = screen.getByRole("button", { name: /previous page/i });
    const nextBtn = screen.getByRole("button", { name: /next page/i });
    expect(prevBtn).toBeDisabled();
    expect(nextBtn).toBeEnabled();

    await user.click(nextBtn);
    await waitFor(() => {
      expect(productApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ page: 2 }),
      );
    });

    // Clear all filters
    await user.click(screen.getByRole("button", { name: /clear all/i }));
    await waitFor(() => {
      expect(productApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({
          page: 1,
          brand: undefined,
          min_price: undefined,
        }),
      );
    });
  }, 15_000);

  it("debounces catalog search input and clears search", async () => {
    vi.useFakeTimers();
    vi.mocked(productApi.listProductsRequest).mockResolvedValue({
      items: [sampleProduct],
      total: 1,
      page: 1,
      page_size: 12,
      total_pages: 1,
    });

    renderRoute("/products");

    const searchInput = screen.getByLabelText("Search catalog");
    fireEvent.change(searchInput, { target: { value: "Studio" } });

    // Before debounce window elapses, no search query is sent yet
    expect(productApi.listProductsRequest).not.toHaveBeenCalledWith(
      expect.objectContaining({ search: "Studio" }),
    );

    await act(async () => {
      vi.advanceTimersByTime(400);
    });

    expect(productApi.listProductsRequest).toHaveBeenCalledWith(
      expect.objectContaining({ search: "Studio", page: 1 }),
    );

    vi.useRealTimers();
  });

  it("renders empty and error states on catalog page", async () => {
    const user = userEvent.setup();
    vi.mocked(productApi.listProductsRequest)
      .mockRejectedValueOnce(new Error("Server error"))
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        page: 1,
        page_size: 12,
        total_pages: 0,
      });

    renderRoute("/products");

    expect(await screen.findByText(/unable to load products/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText(/no matching products/i)).toBeInTheDocument();
  });

  it("renders product details, supports add-to-cart and authenticated wishlist toggle", async () => {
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

    vi.mocked(productApi.getProductByIdRequest).mockResolvedValue(sampleProduct);
    vi.mocked(productApi.getProductRatingSummaryRequest).mockResolvedValue({
      product_id: "prod-100",
      average_rating: "4.50",
      total_reviews: 2,
      verified_purchase_count: 1,
      five_star_count: 1,
      four_star_count: 1,
      three_star_count: 0,
      two_star_count: 0,
      one_star_count: 0,
      five_star_pct: "50.0",
      four_star_pct: "50.0",
      three_star_pct: "0.0",
      two_star_pct: "0.0",
      one_star_pct: "0.0",
    });
    vi.mocked(productApi.listProductReviewsRequest).mockResolvedValue({
      items: [
        {
          id: "rev-1",
          product_id: "prod-100",
          rating: 5,
          title: "Crystal clear sound",
          comment: "Great build quality and comfort.",
          is_verified_purchase: true,
          helpful_count: 3,
          unhelpful_count: 0,
          images: [],
          created_at: "2026-12-02T10:00:00Z",
          updated_at: "2026-12-02T10:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
    });
    vi.mocked(productApi.listProductsRequest).mockResolvedValue({
      items: [sampleProduct],
      total: 1,
      page: 1,
      page_size: 5,
      total_pages: 1,
    });
    vi.mocked(wishlistApi.getDefaultWishlistRequest).mockResolvedValue({
      id: "wl-1",
      name: "Default",
      is_default: true,
      item_count: 0,
      items: [],
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    });
    vi.mocked(wishlistApi.addWishlistItemRequest).mockResolvedValue({
      id: "wl-1",
      name: "Default",
      is_default: true,
      item_count: 1,
      items: [
        {
          id: "wl-item-1",
          wishlist_id: "wl-1",
          product_id: "prod-100",
          variant_id: null,
          product_name: "Studio Monitor Headphones",
          product_slug: "studio-monitor-headphones",
          variant_name: null,
          current_unit_price: "150.00",
          currency: "USD",
          is_product_active: true,
          available_quantity: 10,
          is_in_stock: true,
          created_at: "2026-12-02T10:00:00Z",
        },
      ],
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-02T10:00:00Z",
    });
    vi.mocked(cartApi.addCartItemRequest).mockResolvedValue({
      id: "cart-1",
      status: "active",
      currency: "USD",
      items: [],
      item_count: 1,
      total_quantity: 2,
      subtotal: "300.00",
      has_unavailable_items: false,
      expires_at: "2026-12-20T10:00:00Z",
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
      issued_guest_token: null,
    });

    renderRoute("/products/prod-100");

    expect(
      await screen.findByRole("heading", { name: "Studio Monitor Headphones" }),
    ).toBeInTheDocument();
    expect(screen.getByText("32 Ohm")).toBeInTheDocument();
    expect(await screen.findByText("Crystal clear sound")).toBeInTheDocument();

    // Select variant and increase quantity to 2
    await user.click(screen.getByRole("button", { name: "Matte Black" }));
    await user.click(screen.getByRole("button", { name: "Increase quantity" }));
    await user.click(screen.getByRole("button", { name: /add to cart/i }));

    await waitFor(() => {
      expect(cartApi.addCartItemRequest).toHaveBeenCalledWith({
        product_id: "prod-100",
        variant_id: "var-blk",
        quantity: 2,
      });
    });

    // Save to wishlist
    await user.click(screen.getByRole("button", { name: /save to wishlist/i }));
    await waitFor(() => {
      expect(wishlistApi.addWishlistItemRequest).toHaveBeenCalledWith({
        product_id: "prod-100",
        variant_id: "var-blk",
      });
    });
  });

  it("renders product not-found state on 404 response", async () => {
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
        data: { detail: "Product not found." },
      },
    );
    vi.mocked(productApi.getProductByIdRequest).mockRejectedValueOnce(notFoundError);

    renderRoute("/products/missing-product-id");

    expect(
      await screen.findByRole("heading", { name: /product not found/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back to catalog/i })).toBeInTheDocument();
  });
});
