import type {
  RefundListParams,
  RefundListResponse,
  RefundResponse,
  RefundTransactionResponse,
} from "@/features/refunds/types/refund.types";
import { apiClient } from "@/lib/api-client";

export async function listAdminRefundsRequest(
  params: RefundListParams,
): Promise<RefundListResponse> {
  const response = await apiClient.get<RefundListResponse>("/admin/refunds", {
    params,
  });
  return response.data;
}

export async function getAdminRefundRequest(refundId: string): Promise<RefundResponse> {
  const response = await apiClient.get<RefundResponse>(`/admin/refunds/${refundId}`);
  return response.data;
}

export async function listAdminRefundTransactionsRequest(
  refundId: string,
): Promise<RefundTransactionResponse[]> {
  const response = await apiClient.get<RefundTransactionResponse[]>(
    `/admin/refunds/${refundId}/transactions`,
  );
  return response.data;
}
