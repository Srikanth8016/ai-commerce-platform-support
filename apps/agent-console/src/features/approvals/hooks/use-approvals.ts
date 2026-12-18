import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
  type UseQueryResult,
} from "@tanstack/react-query";
import axios from "axios";
import { toast } from "sonner";

import {
  getApprovalDetailRequest,
  getApprovalHistoryRequest,
  getApprovalsListRequest,
  submitApprovalDecisionRequest,
} from "@/features/approvals/api/approvals-api";
import type {
  ApprovalDecisionPayload,
  ApprovalHistoryParams,
  ApprovalHistoryResponse,
  ApprovalListParams,
  ApprovalListResponse,
  ApprovalRequestDetail,
} from "@/features/approvals/types/approval.types";
import type { EndpointResult } from "@/features/executions/api/executions-api";

export const approvalKeys = {
  all: ["agent-console", "approvals"] as const,
  list: (params: ApprovalListParams) =>
    [...approvalKeys.all, "list", params] as const,
  detail: (approvalId: string) =>
    [...approvalKeys.all, "detail", approvalId] as const,
  history: (params: ApprovalHistoryParams) =>
    [...approvalKeys.all, "history", params] as const,
};

export function useApprovalsList(
  params: ApprovalListParams,
): UseQueryResult<EndpointResult<ApprovalListResponse>> {
  return useQuery({
    queryKey: approvalKeys.list(params),
    queryFn: () => getApprovalsListRequest(params),
    staleTime: 20_000,
    retry: false,
  });
}

export function useApprovalDetail(
  approvalId: string,
): UseQueryResult<EndpointResult<ApprovalRequestDetail>> {
  return useQuery({
    queryKey: approvalKeys.detail(approvalId),
    queryFn: () => getApprovalDetailRequest(approvalId),
    enabled: Boolean(approvalId.trim()),
    staleTime: 20_000,
    retry: false,
  });
}

export function useApprovalHistory(
  params: ApprovalHistoryParams,
): UseQueryResult<EndpointResult<ApprovalHistoryResponse>> {
  return useQuery({
    queryKey: approvalKeys.history(params),
    queryFn: () => getApprovalHistoryRequest(params),
    staleTime: 30_000,
    retry: false,
  });
}

export function useApprovalDecisionMutation(
  approvalId: string,
): UseMutationResult<ApprovalRequestDetail, Error, ApprovalDecisionPayload> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload) => submitApprovalDecisionRequest(approvalId, payload),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: approvalKeys.all });
      toast.success(
        `Approval request ${updated.approval_id} marked as ${updated.status}.`,
      );
    },
    onError: (error) => {
      if (axios.isAxiosError(error) && error.response?.status === 409) {
        toast.error(
          "This approval request was already updated or expired. Refreshing state.",
        );
        void queryClient.invalidateQueries({
          queryKey: approvalKeys.detail(approvalId),
        });
        return;
      }
      toast.error(error.message || "Failed to submit approval decision.");
    },
  });
}
