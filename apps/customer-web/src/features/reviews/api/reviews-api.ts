import { apiClient } from "@/lib/api-client";
import type { PublicReview } from "@/features/products/types/product.types";
import type {
  CustomerReviewResponse,
  ReviewCreateRequest,
  ReviewReportCreateRequest,
  ReviewReportResponse,
  ReviewVoteRequest,
} from "@/features/reviews/types/review.types";

export async function submitProductReviewRequest(
  productId: string,
  payload: ReviewCreateRequest,
): Promise<CustomerReviewResponse> {
  const response = await apiClient.post<CustomerReviewResponse>(
    `/products/${productId}/reviews`,
    payload,
  );
  return response.data;
}

export async function voteReviewRequest(
  reviewId: string,
  payload: ReviewVoteRequest,
): Promise<PublicReview> {
  const response = await apiClient.post<PublicReview>(
    `/reviews/${reviewId}/vote`,
    payload,
  );
  return response.data;
}

export async function reportReviewRequest(
  reviewId: string,
  payload: ReviewReportCreateRequest,
): Promise<ReviewReportResponse> {
  const response = await apiClient.post<ReviewReportResponse>(
    `/reviews/${reviewId}/report`,
    payload,
  );
  return response.data;
}
