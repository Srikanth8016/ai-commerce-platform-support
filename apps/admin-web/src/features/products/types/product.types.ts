export type ProductStatus = "draft" | "active" | "archived";

export type ProductSortBy = "created_at" | "base_price" | "name" | "updated_at";
export type SortOrder = "asc" | "desc";

export interface ProductImageResponse {
  id: string;
  product_id: string;
  image_url: string;
  alt_text: string | null;
  display_order: number;
  is_primary: boolean;
  created_at: string;
}

export interface ProductImageCreatePayload {
  image_url: string;
  alt_text?: string | null;
  display_order: number;
  is_primary: boolean;
}

export interface ProductVariantResponse {
  id: string;
  product_id: string;
  sku: string;
  name: string;
  attributes: Record<string, unknown>;
  price_override: string | number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductResponse {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  short_description: string | null;
  sku: string;
  brand: string | null;
  base_price: string | number;
  sale_price: string | number | null;
  currency: string;
  status: ProductStatus;
  is_featured: boolean;
  is_active: boolean;
  metadata: Record<string, unknown>;
  category_ids: string[];
  images: ProductImageResponse[];
  variants: ProductVariantResponse[];
  average_rating: string | number;
  review_count: number;
  created_at: string;
  updated_at: string;
  created_by: string | null;
  updated_by: string | null;
}

export interface ProductListResponse {
  items: ProductResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ProductListParams {
  page?: number;
  page_size?: number;
  search?: string;
  category_id?: string;
  brand?: string;
  min_price?: number;
  max_price?: number;
  status?: ProductStatus;
  is_featured?: boolean;
  sort_by?: ProductSortBy;
  sort_order?: SortOrder;
}

export interface ProductCreatePayload {
  name: string;
  slug?: string | null;
  description?: string | null;
  short_description?: string | null;
  sku: string;
  brand?: string | null;
  base_price: number | string;
  sale_price?: number | string | null;
  currency: string;
  status: ProductStatus;
  is_featured: boolean;
  is_active: boolean;
  metadata?: Record<string, unknown>;
  category_ids: string[];
}

export type ProductUpdatePayload = Partial<ProductCreatePayload>;
