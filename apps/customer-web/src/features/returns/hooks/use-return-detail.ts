import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { getReturnByIdRequest } from "@/features/returns/api/returns-api";
import { returnKeys } from "@/features/returns/hooks/use-returns";
import type { ReturnRequest } from "@/features/returns/types/return.types";

export function useReturnDetail(
  returnId: string | undefined,
): UseQueryResult<ReturnRequest> {
  return useQuery({
    queryKey: returnKeys.detail(returnId ?? ""),
    queryFn: () => getReturnByIdRequest(returnId ?? ""),
    enabled: Boolean(returnId),
    retry: false,
  });
}
