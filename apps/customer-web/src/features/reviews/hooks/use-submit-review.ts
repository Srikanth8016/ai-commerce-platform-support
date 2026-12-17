import {
  useMutation,
  useQueryClient,
  type UseMutationResult,
} from "@tanstack/react-query";
import { toast } from "sonner";

import { productKeys } from "@/features/products/hooks/use-products";
import type { PublicReview } from "@/features/products/types/product.types";
import {
  reportReviewRequest,
  submitProductReviewRequest,
  voteReviewRequest,
} from "@/features/reviews/api/reviews-api";
import type {
  CustomerReviewResponse,
  ReviewCreateRequest,
  ReviewReportCreateRequest,
  ReviewReportResponse,
  VoteType,
} from "@/features/reviews/types/review.types";
import { extractApiError } from "@/lib/api-client";

export function useSubmitReview(
  productId: string,
): UseMutationResult<CustomerReviewResponse, unknown, ReviewCreateRequest> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: ReviewCreateRequest) =>
      submitProductReviewRequest(productId, payload),
    onSuccess: (review) => {
      void queryClient.invalidateQueries({ queryKey: productKeys.detail(productId) });
      void queryClient.invalidateQueries({
        queryKey: productKeys.ratingSummary(productId),
      });
      if (review.moderation_status === "approved") {
        toast.success("Thank you! Your review has been published.");
      } else {
        toast.success("Review submitted and is pending moderation.");
      }
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to submit review.");
    },
  });
}

export function useVoteReview(
  productId: string,
): UseMutationResult<PublicReview, unknown, { reviewId: string; voteType: VoteType }> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ reviewId, voteType }) =>
      voteReviewRequest(reviewId, { vote_type: voteType }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: productKeys.detail(productId) });
      toast.success("Thanks for your feedback.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to record your vote.");
    },
  });
}

export function useReportReview(): UseMutationResult<
  ReviewReportResponse,
  unknown,
  { reviewId: string; payload: ReviewReportCreateRequest }
> {
  return useMutation({
    mutationFn: ({ reviewId, payload }) => reportReviewRequest(reviewId, payload),
    onSuccess: () => {
      toast.success("Review reported for moderator inspection.");
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to submit review report.");
    },
  });
}
