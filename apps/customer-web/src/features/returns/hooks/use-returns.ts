import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { listReturnsRequest } from "@/features/returns/api/returns-api";
import type {
  ReturnListParams,
  ReturnListResponse,
} from "@/features/returns/types/return.types";

export const returnKeys = {
  all: ["returns"] as const,
  lists: () => [...returnKeys.all, "list"] as const,
  list: (params: ReturnListParams) => [...returnKeys.lists(), params] as const,
  details: () => [...returnKeys.all, "detail"] as const,
  detail: (returnId: string) => [...returnKeys.details(), returnId] as const,
};

export function useReturns(params: ReturnListParams): UseQueryResult<ReturnListResponse> {
  return useQuery({
    queryKey: returnKeys.list(params),
    queryFn: () => listReturnsRequest(params),
    placeholderData: (previousData) => previousData,
    retry: false,
  });
}
