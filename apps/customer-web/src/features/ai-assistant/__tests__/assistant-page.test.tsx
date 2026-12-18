import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { appRoutes } from "@/app/router";
import * as assistantApi from "@/features/ai-assistant/api/assistant-api";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import * as cartApi from "@/features/cart/api/cart.api";
import * as categoryApi from "@/features/categories/api/category.api";
import * as productApi from "@/features/products/api/product.api";
import * as wishlistApi from "@/features/wishlist/api/wishlist.api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/ai-assistant/api/assistant-api", () => ({
  getAiStatusRequest: vi.fn(),
  sendAiChatMessageRequest: vi.fn(),
  listAiConversationsRequest: vi.fn(),
  getAiConversationRequest: vi.fn(),
}));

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

describe("Customer AI Assistant (Phase 4.7)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(categoryApi.listCategoriesRequest).mockResolvedValue([]);
    vi.mocked(productApi.listProductsRequest).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 8,
      total_pages: 0,
    });
    vi.mocked(cartApi.getCartSummaryRequest).mockResolvedValue({
      cart_id: "cart-1",
      status: "active",
      currency: "USD",
      item_count: 0,
      total_quantity: 0,
      subtotal: "0.00",
      has_unavailable_items: false,
    });
    vi.mocked(assistantApi.listAiConversationsRequest).mockResolvedValue([]);
  });

  it("redirects unauthenticated users from /assistant to /login", async () => {
    renderRoute("/assistant");

    expect(
      await screen.findByRole("heading", { name: /sign in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("renders floating entry button and header link on storefront pages", async () => {
    renderRoute("/");

    expect(
      await screen.findByRole("link", {
        name: /open ai shopping and support assistant/i,
      }),
    ).toHaveAttribute("href", "/assistant");
    expect(screen.getByRole("link", { name: /^assistant$/i })).toHaveAttribute(
      "href",
      "/assistant",
    );
  });

  it("renders honest backend-unavailable state when Groq is not configured", async () => {
    authenticateUser();
    vi.mocked(assistantApi.getAiStatusRequest).mockResolvedValueOnce({
      available: false,
      model: null,
    });

    renderRoute("/assistant?productId=prod-1&orderId=ord-1");

    expect(
      await screen.findByRole("heading", { name: /ai shopping & support assistant/i }),
    ).toBeInTheDocument();
    expect(screen.getByText("Backend AI Service Unavailable")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /product prod-1/i })).toHaveAttribute(
      "href",
      "/products/prod-1",
    );
    expect(screen.getByRole("link", { name: /order ord-1/i })).toHaveAttribute(
      "href",
      "/account/orders/ord-1",
    );

    expect(screen.getByLabelText(/message the ai assistant/i)).toBeDisabled();
    expect(screen.getByRole("button", { name: /send message/i })).toBeDisabled();
  });

  it("sends message and renders grounded product and order responses when Groq is enabled", async () => {
    const user = userEvent.setup();
    authenticateUser();
    vi.mocked(assistantApi.getAiStatusRequest).mockResolvedValueOnce({
      available: true,
      model: "llama-3.3-70b-versatile",
    });
    vi.mocked(assistantApi.sendAiChatMessageRequest).mockResolvedValueOnce({
      conversation_id: "conv-1",
      message: {
        id: "msg-2",
        role: "assistant",
        content: "Here is our top wireless headphone and your latest order status.",
        created_at: "2026-12-17T10:00:00Z",
      },
      recommended_products: [
        {
          id: "prod-1",
          name: "Studio Headphones",
          brand: "AudioTech",
          base_price: "199.99",
          sale_price: null,
          currency: "USD",
        },
      ],
      referenced_orders: [
        {
          id: "ord-1",
          order_number: "ORD-20261217-0001",
          status: "confirmed",
          payment_status: "paid",
          total_amount: "199.99",
          currency: "USD",
        },
      ],
      model: "llama-3.3-70b-versatile",
    });

    renderRoute("/assistant");

    expect(
      await screen.findByText(/connected \(llama-3\.3-70b-versatile\)/i),
    ).toBeInTheDocument();

    const composer = screen.getByLabelText(/message the ai assistant/i);
    await user.type(composer, "Recommend headphones");
    await user.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => {
      expect(assistantApi.sendAiChatMessageRequest).toHaveBeenCalledWith({
        message: "Recommend headphones",
        conversation_id: null,
        product_id: null,
        order_id: null,
      });
    });

    expect(
      await screen.findByText(
        /here is our top wireless headphone and your latest order status/i,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Studio Headphones")).toBeInTheDocument();
    expect(screen.getByText(/ORD-20261217-0001/i)).toBeInTheDocument();
  });
});
