import type { RefundResponse } from "@/features/refunds/types/refund.types";
import type {
  ReturnApprovePayload,
  ReturnCompletePayload,
  ReturnInspectPayload,
  ReturnIssueRefundPayload,
  ReturnListParams,
  ReturnListResponse,
  ReturnReceivePayload,
  ReturnRejectPayload,
  ReturnRequestResponse,
} from "@/features/returns/types/return.types";
import { apiClient } from "@/lib/api-client";

export async function listAdminReturnsRequest(
  params: ReturnListParams,
): Promise<ReturnListResponse> {
  const response = await apiClient.get<ReturnListResponse>("/admin/returns", {
    params,
  });
  return response.data;
}

export async function getAdminReturnRequest(
  returnId: string,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.get<ReturnRequestResponse>(
    `/admin/returns/${returnId}`,
  );
  return response.data;
}

export async function approveReturnRequest(
  returnId: string,
  payload: ReturnApprovePayload,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.post<ReturnRequestResponse>(
    `/admin/returns/${returnId}/approve`,
    payload,
  );
  return response.data;
}

export async function rejectReturnRequest(
  returnId: string,
  payload: ReturnRejectPayload,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.post<ReturnRequestResponse>(
    `/admin/returns/${returnId}/reject`,
    payload,
  );
  return response.data;
}

export async function receiveReturnRequest(
  returnId: string,
  payload: ReturnReceivePayload,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.post<ReturnRequestResponse>(
    `/admin/returns/${returnId}/receive`,
    payload,
  );
  return response.data;
}

export async function inspectReturnRequest(
  returnId: string,
  payload: ReturnInspectPayload,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.post<ReturnRequestResponse>(
    `/admin/returns/${returnId}/inspect`,
    payload,
  );
  return response.data;
}

export async function completeReturnRequest(
  returnId: string,
  payload: ReturnCompletePayload,
): Promise<ReturnRequestResponse> {
  const response = await apiClient.post<ReturnRequestResponse>(
    `/admin/returns/${returnId}/complete`,
    payload,
  );
  return response.data;
}

export async function issueRefundForReturnRequest(
  returnId: string,
  payload: ReturnIssueRefundPayload,
): Promise<RefundResponse> {
  const response = await apiClient.post<RefundResponse>(
    `/admin/returns/${returnId}/refund`,
    payload,
  );
  return response.data;
}
