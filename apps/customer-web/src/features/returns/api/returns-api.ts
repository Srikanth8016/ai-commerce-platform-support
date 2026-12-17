import { apiClient } from "@/lib/api-client";
import type {
  ReturnListParams,
  ReturnListResponse,
  ReturnRequest,
  ReturnRequestCreate,
} from "@/features/returns/types/return.types";

export async function listReturnsRequest(
  params: ReturnListParams = {},
): Promise<ReturnListResponse> {
  const cleaned: Record<string, unknown> = {};
  if (params.status) cleaned.status = params.status;
  if (params.limit !== undefined) cleaned.limit = params.limit;
  if (params.offset !== undefined) cleaned.offset = params.offset;

  const response = await apiClient.get<ReturnListResponse>("/returns", {
    params: cleaned,
  });
  return response.data;
}

export async function getReturnByIdRequest(returnId: string): Promise<ReturnRequest> {
  const response = await apiClient.get<ReturnRequest>(`/returns/${returnId}`);
  return response.data;
}

export async function createReturnRequest(
  payload: ReturnRequestCreate,
): Promise<ReturnRequest> {
  const response = await apiClient.post<ReturnRequest>("/returns", payload);
  return response.data;
}

export async function cancelReturnRequest(
  returnId: string,
  reason?: string,
): Promise<ReturnRequest> {
  const response = await apiClient.post<ReturnRequest>(`/returns/${returnId}/cancel`, {
    reason: reason ?? null,
  });
  return response.data;
}
