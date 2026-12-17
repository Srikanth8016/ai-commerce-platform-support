import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listProductsRequest } from "@/features/products/api/products-api";
import type {
  ProductListParams,
  ProductListResponse,
} from "@/features/products/types/product.types";

export const productKeys = {
  all: ["admin-products"] as const,
  list: (params: ProductListParams) => [...productKeys.all, "list", params] as const,
  detail: (productId: string) => [...productKeys.all, "detail", productId] as const,
};

export function useProducts(
  params: ProductListParams,
): UseQueryResult<ProductListResponse> {
  return useQuery({
    queryKey: productKeys.list(params),
    queryFn: () => listProductsRequest(params),
    staleTime: 30_000,
  });
}
