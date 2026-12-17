import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";

import { productKeys } from "@/features/products/hooks/use-products";
import {
  approveReviewRequest,
  hideReviewRequest,
  rejectReviewRequest,
  resolveReviewReportRequest,
  restoreReviewRequest,
} from "@/features/reviews/api/reviews-api";
import { reviewKeys } from "@/features/reviews/hooks/use-reviews";
import type {
  AdminReviewResponse,
  ReviewApprovePayload,
  ReviewModerationReasonPayload,
  ReviewReportResolvePayload,
  ReviewReportResponse,
} from "@/features/reviews/types/review.types";

export function useApproveReview(
  reviewId: string,
): UseMutationResult<AdminReviewResponse, unknown, ReviewApprovePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => approveReviewRequest(reviewId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reviewKeys.all });
      void queryClient.invalidateQueries({ queryKey: reviewKeys.detail(reviewId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useRejectReview(
  reviewId: string,
): UseMutationResult<AdminReviewResponse, unknown, ReviewModerationReasonPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => rejectReviewRequest(reviewId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reviewKeys.all });
      void queryClient.invalidateQueries({ queryKey: reviewKeys.detail(reviewId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useHideReview(
  reviewId: string,
): UseMutationResult<AdminReviewResponse, unknown, ReviewModerationReasonPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => hideReviewRequest(reviewId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reviewKeys.all });
      void queryClient.invalidateQueries({ queryKey: reviewKeys.detail(reviewId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useRestoreReview(
  reviewId: string,
): UseMutationResult<AdminReviewResponse, unknown, ReviewApprovePayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => restoreReviewRequest(reviewId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reviewKeys.all });
      void queryClient.invalidateQueries({ queryKey: reviewKeys.detail(reviewId) });
      void queryClient.invalidateQueries({ queryKey: productKeys.all });
    },
  });
}

export function useResolveReviewReport(): UseMutationResult<
  ReviewReportResponse,
  unknown,
  { reportId: string; payload: ReviewReportResolvePayload }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ reportId, payload }) => resolveReviewReportRequest(reportId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: reviewKeys.all });
    },
  });
}
