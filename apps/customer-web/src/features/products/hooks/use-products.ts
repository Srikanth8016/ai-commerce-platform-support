import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listProductsRequest } from "@/features/products/api/product.api";
import type {
  ProductListResponse,
  ProductQueryParams,
} from "@/features/products/types/product.types";

export const productKeys = {
  all: ["products"] as const,
  lists: () => [...productKeys.all, "list"] as const,
  list: (params: ProductQueryParams) => [...productKeys.lists(), params] as const,
  featured: (limit: number) => [...productKeys.all, "featured", limit] as const,
  details: () => [...productKeys.all, "detail"] as const,
  detail: (productId: string) => [...productKeys.details(), productId] as const,
  reviews: (productId: string, page: number) =>
    [...productKeys.detail(productId), "reviews", page] as const,
  ratingSummary: (productId: string) =>
    [...productKeys.detail(productId), "rating-summary"] as const,
};

export function useProducts(
  params: ProductQueryParams,
  options?: { enabled?: boolean },
): UseQueryResult<ProductListResponse> {
  return useQuery({
    queryKey: productKeys.list(params),
    queryFn: () => listProductsRequest(params),
    enabled: options?.enabled ?? true,
    placeholderData: (previousData) => previousData,
  });
}

export function useFeaturedProducts(limit = 8): UseQueryResult<ProductListResponse> {
  return useQuery({
    queryKey: productKeys.featured(limit),
    queryFn: () =>
      listProductsRequest({
        is_featured: true,
        page: 1,
        page_size: limit,
        sort_by: "created_at",
        sort_order: "desc",
      }),
    staleTime: 2 * 60_000,
  });
}
