import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as inventoryApi from "@/features/inventory/api/inventory-api";
import type { InventoryResponse } from "@/features/inventory/types/inventory.types";
import * as productsApi from "@/features/products/api/products-api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/inventory/api/inventory-api", () => ({
  listInventoryRequest: vi.fn(),
  getInventorySummaryRequest: vi.fn(),
  getInventoryDetailRequest: vi.fn(),
  listLowStockRequest: vi.fn(),
  listOutOfStockRequest: vi.fn(),
  listInventoryTransactionsRequest: vi.fn(),
  updateInventorySettingsRequest: vi.fn(),
  adjustStockRequest: vi.fn(),
  receiveStockRequest: vi.fn(),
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

const inventoryAdminUser: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: ["admin:dashboard:read", "inventory:read", "inventory:manage"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const readOnlyInventoryUser: UserProfile = {
  ...inventoryAdminUser,
  id: "inv-reader",
  permissions: ["admin:dashboard:read", "inventory:read"],
};

const noInventoryUser: UserProfile = {
  ...inventoryAdminUser,
  id: "inv-none",
  permissions: ["admin:dashboard:read"],
};

const sampleRecord: InventoryResponse = {
  id: "inv-1",
  product_id: "prod-1",
  variant_id: null,
  warehouse_code: "BLR-1",
  on_hand_quantity: 12,
  reserved_quantity: 4,
  available_quantity: 8,
  reorder_level: 10,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-16T00:00:00Z",
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderInventoryRoute(initialPath: string): void {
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

describe("Admin Inventory Management (Phase 5.3)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(inventoryAdminUser);
    vi.mocked(inventoryApi.getInventorySummaryRequest).mockResolvedValue({
      total_records: 25,
      total_on_hand: 300,
      total_reserved: 20,
      total_available: 280,
      low_stock_count: 3,
      out_of_stock_count: 1,
    });
  });

  it("renders inventory overview, filters by warehouse, and paginates", async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.listInventoryRequest).mockResolvedValue({
      items: [sampleRecord],
      total: 25,
      page: 1,
      page_size: 20,
      total_pages: 2,
    });

    renderInventoryRoute("/inventory");

    expect(
      await screen.findByRole("heading", { name: /inventory management/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("BLR-1")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("280")).toBeInTheDocument();

    // Filter by warehouse
    await user.type(screen.getByLabelText(/filter by warehouse code/i), "blr-1");
    await user.click(screen.getByRole("button", { name: /apply/i }));
    await waitFor(() => {
      expect(inventoryApi.listInventoryRequest).toHaveBeenCalledWith(
        expect.objectContaining({ warehouse_code: "BLR-1", page: 1 }),
      );
    });

    // Next page
    await user.click(screen.getByRole("button", { name: /next/i }));
    await waitFor(() => {
      expect(inventoryApi.listInventoryRequest).toHaveBeenCalledWith(
        expect.objectContaining({ page: 2 }),
      );
    });
  });

  it("renders inventory details, movement history, threshold update, and stock adjustment", async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getInventoryDetailRequest).mockResolvedValue(sampleRecord);
    vi.mocked(productsApi.getProductRequest).mockResolvedValue({
      id: "prod-1",
      name: "Mechanical Keyboard",
      slug: "mechanical-keyboard",
      description: null,
      short_description: null,
      sku: "KB-MECH-1",
      brand: "KeyCraft",
      base_price: "149.00",
      sale_price: null,
      currency: "USD",
      status: "active",
      is_featured: false,
      is_active: true,
      metadata: {},
      category_ids: [],
      images: [],
      variants: [],
      average_rating: "4.80",
      review_count: 5,
      created_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-01T00:00:00Z",
      created_by: null,
      updated_by: null,
    });
    vi.mocked(inventoryApi.listInventoryTransactionsRequest).mockResolvedValue({
      items: [
        {
          id: "tx-1",
          inventory_id: "inv-1",
          transaction_type: "receive",
          quantity: 12,
          reference_type: "purchase_order",
          reference_id: "PO-101",
          idempotency_key: null,
          reason: "Initial stock",
          notes: null,
          performed_by: "admin-1",
          created_at: "2026-12-10T10:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    vi.mocked(inventoryApi.updateInventorySettingsRequest).mockResolvedValue({
      ...sampleRecord,
      reorder_level: 15,
    });
    vi.mocked(inventoryApi.adjustStockRequest).mockResolvedValue({
      ...sampleRecord,
      on_hand_quantity: 17,
      available_quantity: 13,
    });

    renderInventoryRoute("/inventory/inv-1");

    expect(
      await screen.findByRole("heading", { name: /mechanical keyboard/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Initial stock")).toBeInTheDocument();

    // Update threshold
    const reorderInput = screen.getByLabelText(/reorder level/i);
    await user.clear(reorderInput);
    await user.type(reorderInput, "15");
    await user.click(screen.getByRole("button", { name: /update threshold/i }));
    await waitFor(() => {
      expect(inventoryApi.updateInventorySettingsRequest).toHaveBeenCalledWith("inv-1", {
        reorder_level: 15,
      });
    });

    // Open stock adjustment dialog
    await user.click(screen.getByRole("button", { name: /adjust \/ receive stock/i }));
    await user.clear(screen.getByLabelText(/adjustment delta/i));
    await user.type(screen.getByLabelText(/adjustment delta/i), "5");
    await user.type(screen.getByLabelText(/reason/i), "Cycle count surplus");

    await user.click(screen.getByRole("button", { name: /review adjustment/i }));
    expect(await screen.findByText(/confirm adjusting by 5/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /confirm & apply/i }));
    await waitFor(() => {
      expect(inventoryApi.adjustStockRequest).toHaveBeenCalledWith(
        "inv-1",
        expect.objectContaining({
          adjustment: 5,
          reason: "Cycle count surplus",
        }),
      );
    });
  });

  it("renders low-stock and out-of-stock tabs on /inventory/low-stock", async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.listLowStockRequest).mockResolvedValue({
      items: [sampleRecord],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      alert_type: "low_stock",
    });
    vi.mocked(inventoryApi.listOutOfStockRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 0,
      alert_type: "out_of_stock",
    });

    renderInventoryRoute("/inventory/low-stock");

    expect(
      await screen.findByRole("heading", { name: /low-stock & out-of-stock monitoring/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("BLR-1")).length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole("button", { name: /^out of stock$/i }));
    expect(await screen.findByText(/no inventory records found/i)).toBeInTheDocument();
  });

  it("enforces inventory:read route guard and hides write actions without inventory:manage", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noInventoryUser);
    renderInventoryRoute("/inventory");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(readOnlyInventoryUser);
    vi.mocked(inventoryApi.getInventoryDetailRequest).mockResolvedValue(sampleRecord);
    vi.mocked(inventoryApi.listInventoryTransactionsRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    });

    renderInventoryRoute("/inventory/inv-1");
    expect(await screen.findByText("BLR-1")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /adjust \/ receive stock/i }),
    ).not.toBeInTheDocument();
  });
});
