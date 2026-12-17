export type ProductStatus = "draft" | "active" | "archived";
export type ProductSortBy = "created_at" | "base_price" | "name" | "updated_at";
export type SortOrder = "asc" | "desc";

export interface ProductImage {
  id: string;
  product_id: string;
  image_url: string;
  alt_text: string | null;
  display_order: number;
  is_primary: boolean;
  created_at: string;
}

export interface ProductVariant {
  id: string;
  product_id: string;
  sku: string;
  name: string;
  attributes: Record<string, unknown>;
  price_override: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Product {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  short_description: string | null;
  sku: string;
  brand: string | null;
  base_price: string;
  sale_price: string | null;
  currency: string;
  status: ProductStatus | string;
  is_featured: boolean;
  is_active: boolean;
  metadata: Record<string, unknown>;
  category_ids: string[];
  images: ProductImage[];
  variants: ProductVariant[];
  average_rating: string | number;
  review_count: number;
  created_at: string;
  updated_at: string;
  created_by: string | null;
  updated_by: string | null;
}

export interface ProductListResponse {
  items: Product[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ProductQueryParams {
  page?: number;
  page_size?: number;
  search?: string;
  category_id?: string;
  brand?: string;
  min_price?: string | number;
  max_price?: string | number;
  status?: ProductStatus;
  is_featured?: boolean;
  sort_by?: ProductSortBy;
  sort_order?: SortOrder;
}

export interface ReviewImage {
  id: string;
  image_url: string;
  alt_text: string | null;
  display_order: number;
  created_at: string;
}

export interface PublicReview {
  id: string;
  product_id: string;
  rating: number;
  title: string;
  comment: string;
  is_verified_purchase: boolean;
  helpful_count: number;
  unhelpful_count: number;
  images: ReviewImage[];
  created_at: string;
  updated_at: string;
}

export interface PublicReviewListResponse {
  items: PublicReview[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ProductRatingSummary {
  product_id: string;
  average_rating: string | number;
  total_reviews: number;
  verified_purchase_count: number;
  five_star_count: number;
  four_star_count: number;
  three_star_count: number;
  two_star_count: number;
  one_star_count: number;
  five_star_pct: string | number;
  four_star_pct: string | number;
  three_star_pct: string | number;
  two_star_pct: string | number;
  one_star_pct: string | number;
}

export interface ProductReviewsQueryParams {
  page?: number;
  page_size?: number;
  rating?: number;
  verified_purchase?: boolean;
  sort_by?: "created_at" | "rating" | "helpful_count";
  sort_order?: SortOrder;
}
