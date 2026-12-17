import { apiClient } from "@/lib/api-client";
import type {
  AdminShipmentListResponse,
  AdminShipmentResponse,
  InternalTrackingEventPayload,
  ShipmentCreatePayload,
} from "@/features/fulfilment/types/shipment.types";

export async function listOrderShipmentsRequest(
  orderId: string,
): Promise<AdminShipmentListResponse> {
  const response = await apiClient.get<AdminShipmentListResponse>("/admin/shipments", {
    params: { order_id: orderId, limit: 50, offset: 0 },
  });
  return response.data;
}

export async function createShipmentRequest(
  payload: ShipmentCreatePayload,
): Promise<AdminShipmentResponse> {
  const response = await apiClient.post<AdminShipmentResponse>(
    "/admin/shipments",
    payload,
  );
  return response.data;
}

export async function packShipmentRequest(
  shipmentId: string,
): Promise<AdminShipmentResponse> {
  const response = await apiClient.post<AdminShipmentResponse>(
    `/admin/shipments/${shipmentId}/pack`,
  );
  return response.data;
}

export async function dispatchShipmentRequest(
  shipmentId: string,
): Promise<AdminShipmentResponse> {
  const response = await apiClient.post<AdminShipmentResponse>(
    `/admin/shipments/${shipmentId}/dispatch`,
  );
  return response.data;
}

export async function cancelShipmentRequest(
  shipmentId: string,
  reason?: string | null,
): Promise<AdminShipmentResponse> {
  const response = await apiClient.post<AdminShipmentResponse>(
    `/admin/shipments/${shipmentId}/cancel`,
    reason ? { reason } : {},
  );
  return response.data;
}

export async function recordTrackingEventRequest(
  shipmentId: string,
  payload: InternalTrackingEventPayload,
): Promise<AdminShipmentResponse> {
  const response = await apiClient.post<AdminShipmentResponse>(
    `/admin/shipments/${shipmentId}/events`,
    payload,
  );
  return response.data;
}
