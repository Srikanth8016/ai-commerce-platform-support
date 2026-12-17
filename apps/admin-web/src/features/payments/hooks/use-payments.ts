import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAdminPaymentRequest,
  getPaymentReconciliationReportRequest,
  listAdminPaymentsRequest,
  listAdminPaymentTransactionsRequest,
} from "@/features/payments/api/payments-api";
import type {
  PaymentListParams,
  PaymentListResponse,
  PaymentResponse,
  PaymentTransactionResponse,
  ReconciliationReportResponse,
} from "@/features/payments/types/payment.types";

export const paymentKeys = {
  all: ["admin-payments"] as const,
  list: (params: PaymentListParams) => [...paymentKeys.all, "list", params] as const,
  detail: (paymentId: string) => [...paymentKeys.all, "detail", paymentId] as const,
  transactions: (paymentId: string) =>
    [...paymentKeys.all, "transactions", paymentId] as const,
  reconciliation: (staleMinutes: number) =>
    [...paymentKeys.all, "reconciliation", { staleMinutes }] as const,
};

export function useAdminPayments(
  params: PaymentListParams,
  enabled = true,
): UseQueryResult<PaymentListResponse> {
  return useQuery({
    queryKey: paymentKeys.list(params),
    queryFn: () => listAdminPaymentsRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useAdminPaymentDetail(
  paymentId: string | undefined,
  enabled = true,
): UseQueryResult<PaymentResponse> {
  return useQuery({
    queryKey: paymentKeys.detail(paymentId ?? ""),
    queryFn: () => getAdminPaymentRequest(paymentId as string),
    enabled: Boolean(paymentId) && enabled,
    staleTime: 30_000,
  });
}

export function useAdminPaymentTransactions(
  paymentId: string | undefined,
  enabled = true,
): UseQueryResult<PaymentTransactionResponse[]> {
  return useQuery({
    queryKey: paymentKeys.transactions(paymentId ?? ""),
    queryFn: () => listAdminPaymentTransactionsRequest(paymentId as string),
    enabled: Boolean(paymentId) && enabled,
    staleTime: 30_000,
  });
}

export function usePaymentReconciliationReport(
  enabled: boolean,
  staleMinutes = 30,
): UseQueryResult<ReconciliationReportResponse> {
  return useQuery({
    queryKey: paymentKeys.reconciliation(staleMinutes),
    queryFn: () => getPaymentReconciliationReportRequest(staleMinutes),
    enabled,
    staleTime: 60_000,
    retry: false,
  });
}
