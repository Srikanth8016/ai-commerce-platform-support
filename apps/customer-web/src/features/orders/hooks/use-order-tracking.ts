import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listOrderShipmentsRequest } from "@/features/orders/api/order.api";
import { orderKeys } from "@/features/orders/hooks/use-order";
import type { CustomerShipment } from "@/features/orders/types/order.types";

export function useOrderShipments(
  orderId: string | undefined,
): UseQueryResult<CustomerShipment[]> {
  return useQuery({
    queryKey: orderKeys.shipments(orderId ?? ""),
    queryFn: () => listOrderShipmentsRequest(orderId ?? ""),
    enabled: Boolean(orderId),
    retry: false,
  });
}
