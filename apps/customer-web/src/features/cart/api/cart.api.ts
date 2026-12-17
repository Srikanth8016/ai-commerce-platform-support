import { apiClient, tokenStore } from "@/lib/api-client";
import type {
  AddCartItemPayload,
  Cart,
  CartMergeResponse,
  CartSummary,
  UpdateCartItemPayload,
} from "@/features/cart/types/cart.types";

const GUEST_CART_TOKEN_KEY = "ai_commerce_guest_cart_token";
const GUEST_CART_HEADER = "X-Guest-Cart-Token";

export function getStoredGuestToken(): string | null {
  try {
    return window.localStorage.getItem(GUEST_CART_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function clearStoredGuestToken(): void {
  try {
    window.localStorage.removeItem(GUEST_CART_TOKEN_KEY);
  } catch {
    // Ignore storage errors in restricted environments.
  }
}

function storeGuestToken(token: string | null | undefined): void {
  if (!token) {
    return;
  }
  try {
    window.localStorage.setItem(GUEST_CART_TOKEN_KEY, token);
  } catch {
    // Ignore storage errors in restricted environments.
  }
}

function getGuestCartHeaders(): Record<string, string> | undefined {
  if (tokenStore.getAccessToken()) {
    return undefined;
  }
  const guestToken = getStoredGuestToken();
  return guestToken ? { [GUEST_CART_HEADER]: guestToken } : undefined;
}

export async function getCartSummaryRequest(): Promise<CartSummary> {
  const response = await apiClient.get<CartSummary>("/cart/summary", {
    headers: getGuestCartHeaders(),
  });
  return response.data;
}

export async function getCartRequest(): Promise<Cart> {
  const response = await apiClient.get<Cart>("/cart", {
    headers: getGuestCartHeaders(),
  });
  storeGuestToken(response.data.issued_guest_token);
  return response.data;
}

export async function addCartItemRequest(payload: AddCartItemPayload): Promise<Cart> {
  const response = await apiClient.post<Cart>("/cart/items", payload, {
    headers: getGuestCartHeaders(),
  });
  storeGuestToken(response.data.issued_guest_token);
  return response.data;
}

export async function updateCartItemRequest(
  itemId: string,
  payload: UpdateCartItemPayload,
): Promise<Cart> {
  const response = await apiClient.patch<Cart>(`/cart/items/${itemId}`, payload, {
    headers: getGuestCartHeaders(),
  });
  return response.data;
}

export async function removeCartItemRequest(itemId: string): Promise<Cart> {
  const response = await apiClient.delete<Cart>(`/cart/items/${itemId}`, {
    headers: getGuestCartHeaders(),
  });
  return response.data;
}

export async function clearCartRequest(): Promise<Cart> {
  const response = await apiClient.delete<Cart>("/cart", {
    headers: getGuestCartHeaders(),
  });
  return response.data;
}

export async function mergeGuestCartRequest(guestToken: string): Promise<CartMergeResponse> {
  const response = await apiClient.post<CartMergeResponse>("/cart/merge", {
    guest_token: guestToken,
  });
  clearStoredGuestToken();
  return response.data;
}
