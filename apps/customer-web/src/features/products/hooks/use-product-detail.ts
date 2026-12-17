import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getProductByIdRequest,
  getProductRatingSummaryRequest,
  listProductReviewsRequest,
} from "@/features/products/api/product.api";
import { productKeys } from "@/features/products/hooks/use-products";
import type {
  Product,
  ProductRatingSummary,
  PublicReviewListResponse,
} from "@/features/products/types/product.types";

export function useProductDetail(productId: string | undefined): UseQueryResult<Product> {
  return useQuery({
    queryKey: productKeys.detail(productId ?? ""),
    queryFn: () => getProductByIdRequest(productId ?? ""),
    enabled: Boolean(productId),
    retry: false,
  });
}

export function useProductReviews(
  productId: string | undefined,
  page = 1,
): UseQueryResult<PublicReviewListResponse> {
  return useQuery({
    queryKey: productKeys.reviews(productId ?? "", page),
    queryFn: () =>
      listProductReviewsRequest(productId ?? "", {
        page,
        page_size: 5,
        sort_by: "created_at",
        sort_order: "desc",
      }),
    enabled: Boolean(productId),
  });
}

export function useProductRatingSummary(
  productId: string | undefined,
): UseQueryResult<ProductRatingSummary> {
  return useQuery({
    queryKey: productKeys.ratingSummary(productId ?? ""),
    queryFn: () => getProductRatingSummaryRequest(productId ?? ""),
    enabled: Boolean(productId),
  });
}
