import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAdminRefundRequest,
  listAdminRefundsRequest,
  listAdminRefundTransactionsRequest,
} from "@/features/refunds/api/refunds-api";
import type {
  RefundListParams,
  RefundListResponse,
  RefundResponse,
  RefundTransactionResponse,
} from "@/features/refunds/types/refund.types";

export const refundKeys = {
  all: ["admin-refunds"] as const,
  list: (params: RefundListParams) => [...refundKeys.all, "list", params] as const,
  detail: (refundId: string) => [...refundKeys.all, "detail", refundId] as const,
  transactions: (refundId: string) =>
    [...refundKeys.all, "transactions", refundId] as const,
};

export function useAdminRefunds(
  params: RefundListParams,
  enabled = true,
): UseQueryResult<RefundListResponse> {
  return useQuery({
    queryKey: refundKeys.list(params),
    queryFn: () => listAdminRefundsRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useAdminRefundDetail(
  refundId: string | undefined,
  enabled = true,
): UseQueryResult<RefundResponse> {
  return useQuery({
    queryKey: refundKeys.detail(refundId ?? ""),
    queryFn: () => getAdminRefundRequest(refundId as string),
    enabled: Boolean(refundId) && enabled,
    staleTime: 30_000,
  });
}

export function useAdminRefundTransactions(
  refundId: string | undefined,
  enabled = true,
): UseQueryResult<RefundTransactionResponse[]> {
  return useQuery({
    queryKey: refundKeys.transactions(refundId ?? ""),
    queryFn: () => listAdminRefundTransactionsRequest(refundId as string),
    enabled: Boolean(refundId) && enabled,
    staleTime: 30_000,
  });
}
