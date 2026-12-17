import { apiClient } from "@/lib/api-client";
import type { AddWishlistItemPayload, Wishlist } from "@/features/wishlist/types/wishlist.types";

export async function getDefaultWishlistRequest(): Promise<Wishlist> {
  const response = await apiClient.get<Wishlist>("/wishlist");
  return response.data;
}

export async function addWishlistItemRequest(payload: AddWishlistItemPayload): Promise<Wishlist> {
  const response = await apiClient.post<Wishlist>("/wishlist/items", payload);
  return response.data;
}

export async function removeWishlistItemRequest(itemId: string): Promise<Wishlist> {
  const response = await apiClient.delete<Wishlist>(`/wishlist/items/${itemId}`);
  return response.data;
}

export async function clearWishlistRequest(): Promise<Wishlist> {
  const response = await apiClient.delete<Wishlist>("/wishlist");
  return response.data;
}
