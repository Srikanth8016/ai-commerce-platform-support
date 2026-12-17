import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getCategoryRequest,
  listCategoriesRequest,
} from "@/features/categories/api/categories-api";
import type { CategoryResponse } from "@/features/categories/types/category.types";

export const categoryKeys = {
  all: ["admin-categories"] as const,
  list: (includeInactive: boolean) =>
    [...categoryKeys.all, "list", { includeInactive }] as const,
  detail: (categoryId: string) => [...categoryKeys.all, "detail", categoryId] as const,
};

export function useCategories(
  includeInactive = true,
  enabled = true,
): UseQueryResult<CategoryResponse[]> {
  return useQuery({
    queryKey: categoryKeys.list(includeInactive),
    queryFn: () => listCategoriesRequest(includeInactive),
    enabled,
    staleTime: 60_000,
  });
}

export function useCategoryDetail(
  categoryId: string | undefined,
): UseQueryResult<CategoryResponse> {
  return useQuery({
    queryKey: categoryKeys.detail(categoryId ?? ""),
    queryFn: () => getCategoryRequest(categoryId as string),
    enabled: Boolean(categoryId),
    staleTime: 60_000,
  });
}
