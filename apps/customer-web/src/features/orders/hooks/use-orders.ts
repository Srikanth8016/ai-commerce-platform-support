import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listOrdersRequest } from "@/features/orders/api/order.api";
import { orderKeys } from "@/features/orders/hooks/use-order";
import type {
  OrderListParams,
  OrderListResponse,
} from "@/features/orders/types/order.types";

export function useOrders(params: OrderListParams): UseQueryResult<OrderListResponse> {
  return useQuery({
    queryKey: orderKeys.list(params),
    queryFn: () => listOrdersRequest(params),
    placeholderData: (previousData) => previousData,
    retry: false,
  });
}
