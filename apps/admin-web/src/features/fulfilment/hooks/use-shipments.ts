import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
  type UseQueryResult,
} from "@tanstack/react-query";

import {
  cancelShipmentRequest,
  createShipmentRequest,
  dispatchShipmentRequest,
  listOrderShipmentsRequest,
  packShipmentRequest,
  recordTrackingEventRequest,
} from "@/features/fulfilment/api/fulfilment-api";
import type {
  AdminShipmentListResponse,
  AdminShipmentResponse,
  InternalTrackingEventPayload,
  ShipmentCreatePayload,
} from "@/features/fulfilment/types/shipment.types";
import { orderKeys } from "@/features/orders/hooks/use-orders";

export const shipmentKeys = {
  all: ["admin-shipments"] as const,
  byOrder: (orderId: string) => [...shipmentKeys.all, "order", orderId] as const,
};

export function useOrderShipments(
  orderId: string | undefined,
  enabled = true,
): UseQueryResult<AdminShipmentListResponse> {
  return useQuery({
    queryKey: shipmentKeys.byOrder(orderId ?? ""),
    queryFn: () => listOrderShipmentsRequest(orderId as string),
    enabled: Boolean(orderId) && enabled,
    staleTime: 30_000,
  });
}

export function useCreateShipment(
  orderId: string,
): UseMutationResult<AdminShipmentResponse, unknown, ShipmentCreatePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => createShipmentRequest(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
    },
  });
}

export function usePackShipment(
  orderId: string,
): UseMutationResult<AdminShipmentResponse, unknown, string> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (shipmentId) => packShipmentRequest(shipmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
    },
  });
}

export function useDispatchShipment(
  orderId: string,
): UseMutationResult<AdminShipmentResponse, unknown, string> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (shipmentId) => dispatchShipmentRequest(shipmentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
    },
  });
}

export function useCancelShipment(
  orderId: string,
): UseMutationResult<
  AdminShipmentResponse,
  unknown,
  { shipmentId: string; reason?: string }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ shipmentId, reason }) => cancelShipmentRequest(shipmentId, reason),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
    },
  });
}

export function useRecordTrackingEvent(
  orderId: string,
): UseMutationResult<
  AdminShipmentResponse,
  unknown,
  { shipmentId: string; payload: InternalTrackingEventPayload }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ shipmentId, payload }) =>
      recordTrackingEventRequest(shipmentId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: shipmentKeys.byOrder(orderId) });
      void queryClient.invalidateQueries({ queryKey: orderKeys.detail(orderId) });
    },
  });
}
