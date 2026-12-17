import type {
  PaymentListParams,
  PaymentListResponse,
  PaymentResponse,
  PaymentTransactionResponse,
  ReconciliationReportResponse,
} from "@/features/payments/types/payment.types";
import { apiClient } from "@/lib/api-client";

export async function listAdminPaymentsRequest(
  params: PaymentListParams,
): Promise<PaymentListResponse> {
  const response = await apiClient.get<PaymentListResponse>("/admin/payments", {
    params,
  });
  return response.data;
}

export async function getAdminPaymentRequest(
  paymentId: string,
): Promise<PaymentResponse> {
  const response = await apiClient.get<PaymentResponse>(`/admin/payments/${paymentId}`);
  return response.data;
}

export async function listAdminPaymentTransactionsRequest(
  paymentId: string,
): Promise<PaymentTransactionResponse[]> {
  const response = await apiClient.get<PaymentTransactionResponse[]>(
    `/admin/payments/${paymentId}/transactions`,
  );
  return response.data;
}

export async function getPaymentReconciliationReportRequest(
  stalePendingMinutes = 30,
): Promise<ReconciliationReportResponse> {
  const response = await apiClient.get<ReconciliationReportResponse>(
    "/admin/payments/reconciliation",
    { params: { stale_pending_minutes: stalePendingMinutes } },
  );
  return response.data;
}
