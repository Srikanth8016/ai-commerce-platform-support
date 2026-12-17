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
import * as categoryApi from "@/features/categories/api/category.api";
import type { Category } from "@/features/categories/types/category.types";
import * as productApi from "@/features/products/api/product.api";
import type { Product } from "@/features/products/types/product.types";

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

const sampleCategories: Category[] = [
  {
    id: "cat-electronics-1",
    name: "Electronics",
    slug: "electronics",
    description: "Audio, laptops, and accessories",
    parent_id: null,
    image_url: null,
    is_active: true,
    display_order: 1,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  },
  {
    id: "cat-home-2",
    name: "Home Office",
    slug: "home-office",
    description: "Desks and ergonomic gear",
    parent_id: null,
    image_url: null,
    is_active: true,
    display_order: 2,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
  },
];

const sampleFeaturedProduct: Product = {
  id: "prod-1",
  name: "Noise Canceling Headphones",
  slug: "noise-canceling-headphones",
  description: "Studio-grade wireless headphones.",
  short_description: "Wireless ANC headphones",
  sku: "WH-1000XM5",
  brand: "AudioTech",
  base_price: "299.99",
  sale_price: "249.99",
  currency: "USD",
  status: "active",
  is_featured: true,
  is_active: true,
  metadata: { battery_life: "30 hours" },
  category_ids: ["cat-electronics-1"],
  images: [],
  variants: [],
  average_rating: "4.80",
  review_count: 14,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  created_by: null,
  updated_by: null,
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

function renderHome(initialPath = "/"): void {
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

describe("Customer Homepage (Phase 4.2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(authApi.getMeRequest).mockRejectedValue(new Error("Unauthenticated"));
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 1,
      total_quantity: 2,
      subtotal: "499.98",
      has_unavailable_items: false,
    });
  });

  it("renders hero, categories, featured products, and header cart count", async () => {
    vi.mocked(categoryApi.listCategoriesRequest).mockResolvedValueOnce(sampleCategories);
    vi.mocked(productApi.listProductsRequest).mockResolvedValueOnce({
      items: [sampleFeaturedProduct],
      total: 1,
      page: 1,
      page_size: 8,
      total_pages: 1,
    });

    renderHome("/");

    expect(
      await screen.findByRole("heading", {
        name: /everyday essentials & modern gear/i,
      }),
    ).toBeInTheDocument();

    expect(await screen.findByText("Electronics")).toBeInTheDocument();
    expect(screen.getByText("Home Office")).toBeInTheDocument();
    expect(await screen.findByText("Noise Canceling Headphones")).toBeInTheDocument();
    expect(screen.getByLabelText(/shopping cart, 2 items/i)).toBeInTheDocument();
  });

  it("navigates to catalog with category filter when a category card is clicked", async () => {
    const user = userEvent.setup();
    vi.mocked(categoryApi.listCategoriesRequest).mockResolvedValue(sampleCategories);
    vi.mocked(productApi.listProductsRequest).mockResolvedValue({
      items: [sampleFeaturedProduct],
      total: 1,
      page: 1,
      page_size: 8,
      total_pages: 1,
    });

    renderHome("/");

    const electronicsLink = await screen.findByRole("link", { name: /electronics/i });
    await user.click(electronicsLink);

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent(
        "/products?category_id=cat-electronics-1",
      );
    });
  });

  it("shows empty and error states with retry for categories and featured products", async () => {
    const user = userEvent.setup();
    vi.mocked(categoryApi.listCategoriesRequest)
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce([]);
    vi.mocked(productApi.listProductsRequest)
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        page: 1,
        page_size: 8,
        total_pages: 0,
      });

    renderHome("/");

    expect(await screen.findByText(/unable to load categories/i)).toBeInTheDocument();
    expect(await screen.findByText(/unable to load products/i)).toBeInTheDocument();

    const retryButtons = screen.getAllByRole("button", { name: /retry/i });
    await user.click(retryButtons[0]);
    await user.click(retryButtons[1]);

    expect(await screen.findByText(/no categories available/i)).toBeInTheDocument();
    expect(await screen.findByText(/no featured products right now/i)).toBeInTheDocument();
  });
});
