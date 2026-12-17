import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAdminReturnRequest,
  listAdminReturnsRequest,
} from "@/features/returns/api/returns-api";
import type {
  ReturnListParams,
  ReturnListResponse,
  ReturnRequestResponse,
} from "@/features/returns/types/return.types";

export const returnKeys = {
  all: ["admin-returns"] as const,
  list: (params: ReturnListParams) => [...returnKeys.all, "list", params] as const,
  detail: (returnId: string) => [...returnKeys.all, "detail", returnId] as const,
};

export function useAdminReturns(
  params: ReturnListParams,
  enabled = true,
): UseQueryResult<ReturnListResponse> {
  return useQuery({
    queryKey: returnKeys.list(params),
    queryFn: () => listAdminReturnsRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useAdminReturnDetail(
  returnId: string | undefined,
  enabled = true,
): UseQueryResult<ReturnRequestResponse> {
  return useQuery({
    queryKey: returnKeys.detail(returnId ?? ""),
    queryFn: () => getAdminReturnRequest(returnId as string),
    enabled: Boolean(returnId) && enabled,
    staleTime: 30_000,
  });
}
