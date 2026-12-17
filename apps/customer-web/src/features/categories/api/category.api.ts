import { apiClient } from "@/lib/api-client";
import type { Category, CategoryTreeNode } from "@/features/categories/types/category.types";

export async function listCategoriesRequest(): Promise<Category[]> {
  const response = await apiClient.get<Category[]>("/categories");
  return response.data;
}

export async function getCategoryTreeRequest(): Promise<CategoryTreeNode[]> {
  const response = await apiClient.get<CategoryTreeNode[]>("/categories/tree");
  return response.data;
}

export async function getCategoryRequest(categoryId: string): Promise<Category> {
  const response = await apiClient.get<Category>(`/categories/${categoryId}`);
  return response.data;
}
