import { apiClient } from "@/lib/api-client";
import type {
  ProductCreatePayload,
  ProductImageCreatePayload,
  ProductImageResponse,
  ProductListParams,
  ProductListResponse,
  ProductResponse,
  ProductUpdatePayload,
} from "@/features/products/types/product.types";

export async function listProductsRequest(
  params: ProductListParams,
): Promise<ProductListResponse> {
  const response = await apiClient.get<ProductListResponse>("/products", { params });
  return response.data;
}

export async function getProductRequest(productId: string): Promise<ProductResponse> {
  const response = await apiClient.get<ProductResponse>(`/products/${productId}`);
  return response.data;
}

export async function createProductRequest(
  payload: ProductCreatePayload,
): Promise<ProductResponse> {
  const response = await apiClient.post<ProductResponse>("/products", payload);
  return response.data;
}

export async function updateProductRequest(
  productId: string,
  payload: ProductUpdatePayload,
): Promise<ProductResponse> {
  const response = await apiClient.patch<ProductResponse>(
    `/products/${productId}`,
    payload,
  );
  return response.data;
}

export async function archiveProductRequest(productId: string): Promise<ProductResponse> {
  const response = await apiClient.delete<ProductResponse>(`/products/${productId}`);
  return response.data;
}

export async function addProductImageRequest(
  productId: string,
  payload: ProductImageCreatePayload,
): Promise<ProductImageResponse> {
  const response = await apiClient.post<ProductImageResponse>(
    `/products/${productId}/images`,
    payload,
  );
  return response.data;
}

export async function deleteProductImageRequest(
  productId: string,
  imageId: string,
): Promise<void> {
  await apiClient.delete(`/products/${productId}/images/${imageId}`);
}
