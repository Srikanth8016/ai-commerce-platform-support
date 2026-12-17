import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getCategoryRequest,
  getCategoryTreeRequest,
  listCategoriesRequest,
} from "@/features/categories/api/category.api";
import type { Category, CategoryTreeNode } from "@/features/categories/types/category.types";

export const categoryKeys = {
  all: ["categories"] as const,
  list: () => [...categoryKeys.all, "list"] as const,
  tree: () => [...categoryKeys.all, "tree"] as const,
  detail: (categoryId: string) => [...categoryKeys.all, "detail", categoryId] as const,
};

export function useCategories(): UseQueryResult<Category[]> {
  return useQuery({
    queryKey: categoryKeys.list(),
    queryFn: listCategoriesRequest,
    staleTime: 5 * 60_000,
  });
}

export function useCategoryTree(): UseQueryResult<CategoryTreeNode[]> {
  return useQuery({
    queryKey: categoryKeys.tree(),
    queryFn: getCategoryTreeRequest,
    staleTime: 5 * 60_000,
  });
}

export function useCategory(categoryId: string | undefined): UseQueryResult<Category> {
  return useQuery({
    queryKey: categoryKeys.detail(categoryId ?? ""),
    queryFn: () => getCategoryRequest(categoryId ?? ""),
    enabled: Boolean(categoryId),
    staleTime: 5 * 60_000,
  });
}
