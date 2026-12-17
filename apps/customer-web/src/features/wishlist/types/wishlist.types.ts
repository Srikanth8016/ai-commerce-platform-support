export interface WishlistItem {
  id: string;
  wishlist_id: string;
  product_id: string;
  variant_id: string | null;
  product_name: string;
  product_slug: string;
  variant_name: string | null;
  current_unit_price: string;
  currency: string;
  is_product_active: boolean;
  available_quantity: number;
  is_in_stock: boolean;
  created_at: string;
}

export interface Wishlist {
  id: string;
  name: string;
  is_default: boolean;
  item_count: number;
  items: WishlistItem[];
  created_at: string;
  updated_at: string;
}

export interface AddWishlistItemPayload {
  product_id: string;
  variant_id?: string | null;
  wishlist_id?: string | null;
}
