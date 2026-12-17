import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as categoriesApi from "@/features/categories/api/categories-api";
import type { CategoryResponse } from "@/features/categories/types/category.types";
import * as productsApi from "@/features/products/api/products-api";
import type { ProductResponse } from "@/features/products/types/product.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/categories/api/categories-api", () => ({
  listCategoriesRequest: vi.fn(),
  getCategoryRequest: vi.fn(),
  createCategoryRequest: vi.fn(),
  updateCategoryRequest: vi.fn(),
  deleteCategoryRequest: vi.fn(),
}));

vi.mock("@/features/products/api/products-api", () => ({
  listProductsRequest: vi.fn(),
  getProductRequest: vi.fn(),
  createProductRequest: vi.fn(),
  updateProductRequest: vi.fn(),
  archiveProductRequest: vi.fn(),
  addProductImageRequest: vi.fn(),
  deleteProductImageRequest: vi.fn(),
}));

const adminUser: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: ["admin:dashboard:read", "orders:read", "inventory:read"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const sampleCategory: CategoryResponse = {
  id: "cat-1",
  name: "Audio",
  slug: "audio",
  description: "Headphones and speakers",
  parent_id: null,
  image_url: null,
  is_active: true,
  display_order: 1,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const sampleProduct: ProductResponse = {
  id: "prod-1",
  name: "Studio Headphones",
  slug: "studio-headphones",
  description: "High-fidelity wireless headphones",
  short_description: "Wireless ANC",
  sku: "WH-1000",
  brand: "AudioTech",
  base_price: "299.99",
  sale_price: "249.99",
  currency: "USD",
  status: "active",
  is_featured: true,
  is_active: true,
  metadata: {},
  category_ids: ["cat-1"],
  images: [],
  variants: [],
  average_rating: "4.50",
  review_count: 12,
  created_at: "2026-12-10T00:00:00Z",
  updated_at: "2026-12-10T00:00:00Z",
  created_by: "admin-1",
  updated_by: "admin-1",
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderProductsRoute(initialPath: string): void {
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
          <RoutesHarness />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Admin Product Management (Phase 5.2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    vi.mocked(categoriesApi.listCategoriesRequest).mockResolvedValue([sampleCategory]);
  });

  it("renders products table, filters, paginates, and archives product", async () => {
    const user = userEvent.setup();
    vi.mocked(productsApi.listProductsRequest).mockResolvedValue({
      items: [sampleProduct],
      total: 25,
      page: 1,
      page_size: 20,
      total_pages: 2,
    });
    vi.mocked(productsApi.archiveProductRequest).mockResolvedValue({
      ...sampleProduct,
      status: "archived",
      is_active: false,
    });

    renderProductsRoute("/products");

    expect(
      await screen.findByRole("heading", { name: /^products$/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("Studio Headphones")).length).toBeGreaterThanOrEqual(
      1,
    );
    expect(screen.getAllByText(/WH-1000/).length).toBeGreaterThanOrEqual(1);

    // Filter by status
    await user.selectOptions(screen.getByLabelText(/filter by status/i), "draft");
    await waitFor(() => {
      expect(productsApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ status: "draft", page: 1 }),
      );
    });

    // Clear filters
    await user.click(screen.getByRole("button", { name: /clear filters/i }));

    // Next page
    await user.click(screen.getByRole("button", { name: /next/i }));
    await waitFor(() => {
      expect(productsApi.listProductsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ page: 2 }),
      );
    });

    // Archive confirmation
    const archiveButtons = screen.getAllByRole("button", {
      name: /archive studio headphones/i,
    });
    await user.click(archiveButtons[0]);
    expect(screen.getByText(/are you sure you want to archive/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /archive product/i }));
    await waitFor(() => {
      expect(productsApi.archiveProductRequest).toHaveBeenCalledWith("prod-1");
    });
  });

  it("validates create product form, handles duplicate SKU 409, and creates product", async () => {
    const user = userEvent.setup();
    renderProductsRoute("/products/new");

    expect(
      await screen.findByRole("heading", { name: /create product/i }),
    ).toBeInTheDocument();

    // Submit empty form
    await user.click(screen.getByRole("button", { name: /create product/i }));
    expect(await screen.findByText(/product name is required/i)).toBeInTheDocument();
    expect(screen.getByText(/sku is required/i)).toBeInTheDocument();

    // Fill valid fields
    await user.type(screen.getByLabelText(/product name/i), "Pro Monitor");
    await user.type(screen.getByLabelText(/^sku/i), "MON-4K");
    await user.clear(screen.getByLabelText(/base price/i));
    await user.type(screen.getByLabelText(/base price/i), "499.00");

    // Duplicate SKU 409 error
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
        data: { error: { code: "conflict", message: "Product SKU already exists." } },
      },
    );
    vi.mocked(productsApi.createProductRequest).mockRejectedValueOnce(conflictError);

    await user.click(screen.getByRole("button", { name: /create product/i }));
    expect(await screen.findByText(/product sku already exists/i)).toBeInTheDocument();

    // Successful create -> navigates to edit page
    vi.mocked(productsApi.createProductRequest).mockResolvedValueOnce({
      ...sampleProduct,
      id: "prod-2",
      name: "Pro Monitor",
      sku: "MON-4K",
    });
    vi.mocked(productsApi.getProductRequest).mockResolvedValueOnce({
      ...sampleProduct,
      id: "prod-2",
      name: "Pro Monitor",
      sku: "MON-4K",
    });

    await user.click(screen.getByRole("button", { name: /create product/i }));
    expect(
      await screen.findByRole("heading", { name: /edit pro monitor/i }),
    ).toBeInTheDocument();
  });

  it("populates edit product form, updates product, and manages image URLs", async () => {
    const user = userEvent.setup();
    vi.mocked(productsApi.getProductRequest).mockResolvedValue(sampleProduct);
    vi.mocked(productsApi.updateProductRequest).mockResolvedValue({
      ...sampleProduct,
      name: "Studio Headphones V2",
    });
    vi.mocked(productsApi.addProductImageRequest).mockResolvedValue({
      id: "img-1",
      product_id: "prod-1",
      image_url: "https://cdn.example.com/headphones.jpg",
      alt_text: "Front view",
      display_order: 0,
      is_primary: true,
      created_at: "2026-12-10T00:00:00Z",
    });

    renderProductsRoute("/products/prod-1/edit");

    expect(
      await screen.findByRole("heading", { name: /edit studio headphones/i }),
    ).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/product name/i));
    await user.type(screen.getByLabelText(/product name/i), "Studio Headphones V2");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(productsApi.updateProductRequest).toHaveBeenCalledWith(
        "prod-1",
        expect.objectContaining({ name: "Studio Headphones V2" }),
      );
    });

    // Add image URL
    await user.type(
      screen.getByLabelText(/image url/i),
      "https://cdn.example.com/headphones.jpg",
    );
    await user.click(screen.getByRole("button", { name: /add image url/i }));

    await waitFor(() => {
      expect(productsApi.addProductImageRequest).toHaveBeenCalledWith(
        "prod-1",
        expect.objectContaining({ image_url: "https://cdn.example.com/headphones.jpg" }),
      );
    });
  });

  it("renders empty and error states with retry on products page", async () => {
    const user = userEvent.setup();
    vi.mocked(productsApi.listProductsRequest).mockRejectedValueOnce(
      new Error("Server error"),
    );

    renderProductsRoute("/products");

    expect(await screen.findByText(/failed to load products/i)).toBeInTheDocument();

    vi.mocked(productsApi.listProductsRequest).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 0,
    });

    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText(/no products found/i)).toBeInTheDocument();
  });
});
