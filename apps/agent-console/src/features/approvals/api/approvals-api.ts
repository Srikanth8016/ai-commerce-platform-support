import type {
  ApprovalDecisionPayload,
  ApprovalHistoryParams,
  ApprovalHistoryResponse,
  ApprovalListParams,
  ApprovalListResponse,
  ApprovalRequestDetail,
} from "@/features/approvals/types/approval.types";
import { apiClient } from "@/lib/api-client";
import { type EndpointResult, isEndpointUnavailable } from "@/lib/endpoint-utils";

export async function getApprovalsListRequest(
  params: ApprovalListParams,
): Promise<EndpointResult<ApprovalListResponse>> {
  try {
    const response = await apiClient.get<ApprovalListResponse>("/admin/ai/approvals", {
      params,
    });
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return { supported: false, endpoint: "/api/v1/admin/ai/approvals" };
    }
    throw error;
  }
}

export async function getApprovalDetailRequest(
  approvalId: string,
): Promise<EndpointResult<ApprovalRequestDetail>> {
  try {
    const response = await apiClient.get<ApprovalRequestDetail>(
      `/admin/ai/approvals/${encodeURIComponent(approvalId)}`,
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return {
        supported: false,
        endpoint: "/api/v1/admin/ai/approvals/{approval_id}",
      };
    }
    throw error;
  }
}

export async function getApprovalHistoryRequest(
  params: ApprovalHistoryParams,
): Promise<EndpointResult<ApprovalHistoryResponse>> {
  try {
    const response = await apiClient.get<ApprovalHistoryResponse>(
      "/admin/ai/approvals/history",
      { params },
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return { supported: false, endpoint: "/api/v1/admin/ai/approvals/history" };
    }
    throw error;
  }
}

export async function submitApprovalDecisionRequest(
  approvalId: string,
  payload: ApprovalDecisionPayload,
): Promise<ApprovalRequestDetail> {
  const response = await apiClient.post<ApprovalRequestDetail>(
    `/admin/ai/approvals/${encodeURIComponent(approvalId)}/decision`,
    payload,
  );
  return response.data;
}
