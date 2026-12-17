export interface CartItem {
  id: string;
  product_id: string;
  variant_id: string | null;
  product_name: string;
  product_slug: string;
  variant_name: string | null;
  quantity: number;
  unit_price_snapshot: string;
  current_unit_price: string;
  price_changed: boolean;
  line_subtotal: string;
  currency: string;
  available_quantity: number;
  is_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface Cart {
  id: string;
  status: string;
  currency: string;
  items: CartItem[];
  item_count: number;
  total_quantity: number;
  subtotal: string;
  has_unavailable_items: boolean;
  expires_at: string;
  created_at: string;
  updated_at: string;
  issued_guest_token: string | null;
}

export interface CartSummary {
  cart_id: string;
  status: string;
  currency: string;
  item_count: number;
  total_quantity: number;
  subtotal: string;
  has_unavailable_items: boolean;
}

export interface AddCartItemPayload {
  product_id: string;
  variant_id?: string | null;
  quantity: number;
}

export interface UpdateCartItemPayload {
  quantity: number;
}

export interface CartMergeResponse {
  cart: Cart;
  merged_item_count: number;
  skipped_items: Array<{
    product_id: string;
    variant_id: string | null;
    requested_quantity: number;
    merged_quantity: number;
    reason: string;
  }>;
  already_merged: boolean;
}
