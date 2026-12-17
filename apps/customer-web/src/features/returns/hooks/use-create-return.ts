import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { toast } from "sonner";

import {
  cancelReturnRequest,
  createReturnRequest,
} from "@/features/returns/api/returns-api";
import { returnKeys } from "@/features/returns/hooks/use-returns";
import type {
  ReturnRequest,
  ReturnRequestCreate,
} from "@/features/returns/types/return.types";
import { extractApiError } from "@/lib/api-client";

export function useCreateReturn(): UseMutationResult<
  ReturnRequest,
  unknown,
  ReturnRequestCreate
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: ReturnRequestCreate) => createReturnRequest(payload),
    onSuccess: (created) => {
      queryClient.setQueryData(returnKeys.detail(created.id), created);
      void queryClient.invalidateQueries({ queryKey: returnKeys.lists() });
      toast.success(`Return request ${created.return_number} submitted.`);
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to submit return request.");
    },
  });
}

export function useCancelReturn(): UseMutationResult<
  ReturnRequest,
  unknown,
  { returnId: string; reason?: string }
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ returnId, reason }) => cancelReturnRequest(returnId, reason),
    onSuccess: (updated) => {
      queryClient.setQueryData(returnKeys.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: returnKeys.lists() });
      toast.success(`Return request ${updated.return_number} cancelled.`);
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to cancel return request.");
    },
  });
}
