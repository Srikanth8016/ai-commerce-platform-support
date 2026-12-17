import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import {
  createCategoryRequest,
  deleteCategoryRequest,
  updateCategoryRequest,
} from "@/features/categories/api/categories-api";
import { categoryKeys } from "@/features/categories/hooks/use-categories";
import type {
  CategoryCreatePayload,
  CategoryDeleteResponse,
  CategoryResponse,
  CategoryUpdatePayload,
} from "@/features/categories/types/category.types";
import { productKeys } from "@/features/products/hooks/use-products";

export function useCreateCategory(): UseMutationResult<
  CategoryResponse,
  unknown,
  CategoryCreatePayload
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => createCategoryRequest(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: categoryKeys.all });
    },
  });
}

export function useUpdateCategory(
  categoryId: string,
): UseMutationResult<CategoryResponse, unknown, CategoryUpdatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => updateCategoryRequest(categoryId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: categoryKeys.all });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useDeleteCategory(): UseMutationResult<
  CategoryDeleteResponse,
  unknown,
  string
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (categoryId) => deleteCategoryRequest(categoryId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: categoryKeys.all });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}
