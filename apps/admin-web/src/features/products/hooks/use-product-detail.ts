import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { getProductRequest } from "@/features/products/api/products-api";
import { productKeys } from "@/features/products/hooks/use-products";
import type { ProductResponse } from "@/features/products/types/product.types";

export function useProductDetail(
  productId: string | undefined,
): UseQueryResult<ProductResponse> {
  return useQuery({
    queryKey: productKeys.detail(productId ?? ""),
    queryFn: () => getProductRequest(productId as string),
    enabled: Boolean(productId),
    staleTime: 30_000,
  });
}
