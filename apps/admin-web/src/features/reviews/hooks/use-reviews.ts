import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAdminReviewRequest,
  listAdminReviewsRequest,
  listReviewReportsRequest,
} from "@/features/reviews/api/reviews-api";
import type {
  AdminReviewListParams,
  AdminReviewListResponse,
  AdminReviewResponse,
  ReportStatus,
  ReviewReportListResponse,
} from "@/features/reviews/types/review.types";

export const reviewKeys = {
  all: ["admin-reviews"] as const,
  list: (params: AdminReviewListParams) => [...reviewKeys.all, "list", params] as const,
  detail: (reviewId: string) => [...reviewKeys.all, "detail", reviewId] as const,
  reports: (status?: ReportStatus, page = 1, pageSize = 20) =>
    [...reviewKeys.all, "reports", { status, page, pageSize }] as const,
};

export function useAdminReviews(
  params: AdminReviewListParams,
  enabled = true,
): UseQueryResult<AdminReviewListResponse> {
  return useQuery({
    queryKey: reviewKeys.list(params),
    queryFn: () => listAdminReviewsRequest(params),
    enabled,
    staleTime: 30_000,
  });
}

export function useAdminReviewDetail(
  reviewId: string | undefined,
  enabled = true,
): UseQueryResult<AdminReviewResponse> {
  return useQuery({
    queryKey: reviewKeys.detail(reviewId ?? ""),
    queryFn: () => getAdminReviewRequest(reviewId as string),
    enabled: Boolean(reviewId) && enabled,
    staleTime: 30_000,
  });
}

export function useReviewReports(
  status?: ReportStatus,
  page = 1,
  pageSize = 20,
  enabled = true,
): UseQueryResult<ReviewReportListResponse> {
  return useQuery({
    queryKey: reviewKeys.reports(status, page, pageSize),
    queryFn: () => listReviewReportsRequest(status, page, pageSize),
    enabled,
    staleTime: 30_000,
  });
}
