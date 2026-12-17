import { apiClient } from "@/lib/api-client";
import type {
  Product,
  ProductListResponse,
  ProductQueryParams,
  ProductRatingSummary,
  ProductReviewsQueryParams,
  PublicReviewListResponse,
} from "@/features/products/types/product.types";

function cleanQueryParams<T extends object>(params: T): Record<string, unknown> {
  const cleaned: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      cleaned[key] = value;
    }
  }
  return cleaned;
}

export async function listProductsRequest(
  params: ProductQueryParams = {},
): Promise<ProductListResponse> {
  const response = await apiClient.get<ProductListResponse>("/products", {
    params: cleanQueryParams(params),
  });
  return response.data;
}

export async function getProductByIdRequest(productId: string): Promise<Product> {
  const response = await apiClient.get<Product>(`/products/${productId}`);
  return response.data;
}

export async function getProductBySlugRequest(slug: string): Promise<Product> {
  const response = await apiClient.get<Product>(`/products/slug/${slug}`);
  return response.data;
}

export async function listProductReviewsRequest(
  productId: string,
  params: ProductReviewsQueryParams = {},
): Promise<PublicReviewListResponse> {
  const response = await apiClient.get<PublicReviewListResponse>(
    `/products/${productId}/reviews`,
    {
      params: cleanQueryParams(params),
    },
  );
  return response.data;
}

export async function getProductRatingSummaryRequest(
  productId: string,
): Promise<ProductRatingSummary> {
  const response = await apiClient.get<ProductRatingSummary>(
    `/products/${productId}/rating-summary`,
  );
  return response.data;
}
