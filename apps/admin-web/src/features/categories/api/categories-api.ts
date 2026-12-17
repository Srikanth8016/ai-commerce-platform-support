import { apiClient } from "@/lib/api-client";
import type {
  CategoryCreatePayload,
  CategoryDeleteResponse,
  CategoryResponse,
  CategoryUpdatePayload,
} from "@/features/categories/types/category.types";

export async function listCategoriesRequest(
  includeInactive = true,
): Promise<CategoryResponse[]> {
  const response = await apiClient.get<CategoryResponse[]>("/categories", {
    params: { include_inactive: includeInactive },
  });
  return response.data;
}

export async function getCategoryRequest(categoryId: string): Promise<CategoryResponse> {
  const response = await apiClient.get<CategoryResponse>(`/categories/${categoryId}`);
  return response.data;
}

export async function createCategoryRequest(
  payload: CategoryCreatePayload,
): Promise<CategoryResponse> {
  const response = await apiClient.post<CategoryResponse>("/categories", payload);
  return response.data;
}

export async function updateCategoryRequest(
  categoryId: string,
  payload: CategoryUpdatePayload,
): Promise<CategoryResponse> {
  const response = await apiClient.patch<CategoryResponse>(
    `/categories/${categoryId}`,
    payload,
  );
  return response.data;
}

export async function deleteCategoryRequest(
  categoryId: string,
): Promise<CategoryDeleteResponse> {
  const response = await apiClient.delete<CategoryDeleteResponse>(
    `/categories/${categoryId}`,
  );
  return response.data;
}
