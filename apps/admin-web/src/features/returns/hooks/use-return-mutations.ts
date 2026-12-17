import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import { orderKeys } from "@/features/orders/hooks/use-orders";
import { paymentKeys } from "@/features/payments/hooks/use-payments";
import { refundKeys } from "@/features/refunds/hooks/use-refunds";
import type { RefundResponse } from "@/features/refunds/types/refund.types";
import {
  approveReturnRequest,
  completeReturnRequest,
  inspectReturnRequest,
  issueRefundForReturnRequest,
  receiveReturnRequest,
  rejectReturnRequest,
} from "@/features/returns/api/returns-api";
import { returnKeys } from "@/features/returns/hooks/use-returns";
import type {
  ReturnApprovePayload,
  ReturnCompletePayload,
  ReturnInspectPayload,
  ReturnIssueRefundPayload,
  ReturnReceivePayload,
  ReturnRejectPayload,
  ReturnRequestResponse,
} from "@/features/returns/types/return.types";

export function useApproveReturn(
  returnId: string,
): UseMutationResult<ReturnRequestResponse, unknown, ReturnApprovePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => approveReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
    },
  });
}

export function useRejectReturn(
  returnId: string,
): UseMutationResult<ReturnRequestResponse, unknown, ReturnRejectPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => rejectReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
    },
  });
}

export function useReceiveReturn(
  returnId: string,
): UseMutationResult<ReturnRequestResponse, unknown, ReturnReceivePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => receiveReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
    },
  });
}

export function useInspectReturn(
  returnId: string,
): UseMutationResult<ReturnRequestResponse, unknown, ReturnInspectPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => inspectReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
    },
  });
}

export function useCompleteReturn(
  returnId: string,
): UseMutationResult<ReturnRequestResponse, unknown, ReturnCompletePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => completeReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
    },
  });
}

export function useIssueRefundForReturn(
  returnId: string,
): UseMutationResult<RefundResponse, unknown, ReturnIssueRefundPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => issueRefundForReturnRequest(returnId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: returnKeys.all });
      void queryClient.invalidateQueries({ queryKey: returnKeys.detail(returnId) });
      void queryClient.invalidateQueries({ queryKey: refundKeys.all });
      void queryClient.invalidateQueries({ queryKey: paymentKeys.all });
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
    },
  });
}
