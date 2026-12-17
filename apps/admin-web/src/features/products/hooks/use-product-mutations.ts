import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import {
  addProductImageRequest,
  archiveProductRequest,
  createProductRequest,
  deleteProductImageRequest,
  updateProductRequest,
} from "@/features/products/api/products-api";
import { productKeys } from "@/features/products/hooks/use-products";
import type {
  ProductCreatePayload,
  ProductImageCreatePayload,
  ProductImageResponse,
  ProductResponse,
  ProductUpdatePayload,
} from "@/features/products/types/product.types";

export function useCreateProduct(): UseMutationResult<
  ProductResponse,
  unknown,
  ProductCreatePayload
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => createProductRequest(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useUpdateProduct(
  productId: string,
): UseMutationResult<ProductResponse, unknown, ProductUpdatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => updateProductRequest(productId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
      void queryClient.invalidateQueries({ queryKey: productKeys.detail(productId) });
    },
  });
}

export function useArchiveProduct(): UseMutationResult<ProductResponse, unknown, string> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (productId) => archiveProductRequest(productId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useAddProductImage(
  productId: string,
): UseMutationResult<ProductImageResponse, unknown, ProductImageCreatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => addProductImageRequest(productId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.detail(productId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useDeleteProductImage(
  productId: string,
): UseMutationResult<void, unknown, string> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (imageId) => deleteProductImageRequest(productId, imageId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.detail(productId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}
