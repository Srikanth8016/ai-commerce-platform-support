import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as categoriesApi from "@/features/categories/api/categories-api";
import type { CategoryResponse } from "@/features/categories/types/category.types";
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

const sampleCategories: CategoryResponse[] = [
  {
    id: "cat-1",
    name: "Electronics",
    slug: "electronics",
    description: "Devices and accessories",
    parent_id: null,
    image_url: null,
    is_active: true,
    display_order: 1,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
  },
];

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderCategoriesRoute(initialPath: string): void {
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

describe("Admin Category Management (Phase 5.2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
  });

  it("renders categories list, searches, and safely deletes/deactivates category", async () => {
    const user = userEvent.setup();
    vi.mocked(categoriesApi.listCategoriesRequest).mockResolvedValue(sampleCategories);
    vi.mocked(categoriesApi.deleteCategoryRequest).mockResolvedValue({
      id: "cat-1",
      action: "deactivated",
      message: "Category deactivated because it contains products.",
    });

    renderCategoriesRoute("/categories");

    expect(
      await screen.findByRole("heading", { name: /^categories$/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("Electronics")).length).toBeGreaterThanOrEqual(1);

    // Search filter
    await user.type(screen.getByLabelText(/search categories/i), "nonexistent");
    expect(screen.getByText(/no categories found/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /clear category search/i }));
    expect(screen.getAllByText("Electronics").length).toBeGreaterThanOrEqual(1);

    // Delete / deactivate
    const deleteButtons = screen.getAllByRole("button", {
      name: /delete or deactivate electronics/i,
    });
    await user.click(deleteButtons[0]);
    expect(screen.getByText(/delete or deactivate category/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /remove category/i }));

    await waitFor(() => {
      expect(categoriesApi.deleteCategoryRequest).toHaveBeenCalledWith("cat-1");
    });
  });

  it("validates and creates a new category", async () => {
    const user = userEvent.setup();
    vi.mocked(categoriesApi.listCategoriesRequest).mockResolvedValue(sampleCategories);
    vi.mocked(categoriesApi.createCategoryRequest).mockResolvedValue({
      ...sampleCategories[0],
      id: "cat-2",
      name: "Wearables",
      slug: "wearables",
    });

    renderCategoriesRoute("/categories/new");

    expect(
      await screen.findByRole("heading", { name: /create category/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /create category/i }));
    expect(await screen.findByText(/category name is required/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText(/category name/i), "Wearables");
    await user.click(screen.getByRole("button", { name: /create category/i }));

    await waitFor(() => {
      expect(categoriesApi.createCategoryRequest).toHaveBeenCalledWith(
        expect.objectContaining({ name: "Wearables" }),
      );
    });
  });

  it("populates and updates an existing category", async () => {
    const user = userEvent.setup();
    vi.mocked(categoriesApi.listCategoriesRequest).mockResolvedValue(sampleCategories);
    vi.mocked(categoriesApi.getCategoryRequest).mockResolvedValue(sampleCategories[0]);
    vi.mocked(categoriesApi.updateCategoryRequest).mockResolvedValue({
      ...sampleCategories[0],
      name: "Consumer Electronics",
    });

    renderCategoriesRoute("/categories/cat-1/edit");

    expect(
      await screen.findByRole("heading", { name: /edit electronics/i }),
    ).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/category name/i));
    await user.type(screen.getByLabelText(/category name/i), "Consumer Electronics");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(categoriesApi.updateCategoryRequest).toHaveBeenCalledWith(
        "cat-1",
        expect.objectContaining({ name: "Consumer Electronics" }),
      );
    });
  });
});
