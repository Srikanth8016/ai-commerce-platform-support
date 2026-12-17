import { apiClient } from "@/lib/api-client";
import type {
  PaymentIntentCreateRequest,
  PaymentResponse,
} from "@/features/checkout/types/payment.types";
import type { CheckoutRequest, Order } from "@/features/orders/types/order.types";

export async function checkoutOrderRequest(payload: CheckoutRequest): Promise<Order> {
  const response = await apiClient.post<Order>("/orders/checkout", payload);
  return response.data;
}

export async function createPaymentIntentRequest(
  payload: PaymentIntentCreateRequest,
): Promise<PaymentResponse> {
  const response = await apiClient.post<PaymentResponse>("/payments/intent", payload);
  return response.data;
}

export async function authorizePaymentRequest(paymentId: string): Promise<PaymentResponse> {
  const response = await apiClient.post<PaymentResponse>(`/payments/${paymentId}/authorize`);
  return response.data;
}

export async function capturePaymentRequest(paymentId: string): Promise<PaymentResponse> {
  const response = await apiClient.post<PaymentResponse>(`/payments/${paymentId}/capture`);
  return response.data;
}

export async function listOrderPaymentsRequest(orderId: string): Promise<PaymentResponse[]> {
  const response = await apiClient.get<PaymentResponse[]>(`/payments/order/${orderId}`);
  return response.data;
}
