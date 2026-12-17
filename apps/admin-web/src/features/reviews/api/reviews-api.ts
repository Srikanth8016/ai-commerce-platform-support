import type {
  AdminReviewListParams,
  AdminReviewListResponse,
  AdminReviewResponse,
  ReportStatus,
  ReviewApprovePayload,
  ReviewModerationReasonPayload,
  ReviewReportListResponse,
  ReviewReportResolvePayload,
  ReviewReportResponse,
} from "@/features/reviews/types/review.types";
import { apiClient } from "@/lib/api-client";

export async function listAdminReviewsRequest(
  params: AdminReviewListParams,
): Promise<AdminReviewListResponse> {
  const response = await apiClient.get<AdminReviewListResponse>("/admin/reviews", {
    params,
  });
  return response.data;
}

export async function getAdminReviewRequest(
  reviewId: string,
): Promise<AdminReviewResponse> {
  const response = await apiClient.get<AdminReviewResponse>(`/admin/reviews/${reviewId}`);
  return response.data;
}

export async function approveReviewRequest(
  reviewId: string,
  payload: ReviewApprovePayload,
): Promise<AdminReviewResponse> {
  const response = await apiClient.post<AdminReviewResponse>(
    `/admin/reviews/${reviewId}/approve`,
    payload,
  );
  return response.data;
}

export async function rejectReviewRequest(
  reviewId: string,
  payload: ReviewModerationReasonPayload,
): Promise<AdminReviewResponse> {
  const response = await apiClient.post<AdminReviewResponse>(
    `/admin/reviews/${reviewId}/reject`,
    payload,
  );
  return response.data;
}

export async function hideReviewRequest(
  reviewId: string,
  payload: ReviewModerationReasonPayload,
): Promise<AdminReviewResponse> {
  const response = await apiClient.post<AdminReviewResponse>(
    `/admin/reviews/${reviewId}/hide`,
    payload,
  );
  return response.data;
}

export async function restoreReviewRequest(
  reviewId: string,
  payload: ReviewApprovePayload,
): Promise<AdminReviewResponse> {
  const response = await apiClient.post<AdminReviewResponse>(
    `/admin/reviews/${reviewId}/restore`,
    payload,
  );
  return response.data;
}

export async function listReviewReportsRequest(
  status?: ReportStatus,
  page = 1,
  pageSize = 20,
): Promise<ReviewReportListResponse> {
  const response = await apiClient.get<ReviewReportListResponse>(
    "/admin/reviews/reports",
    { params: { status, page, page_size: pageSize } },
  );
  return response.data;
}

export async function resolveReviewReportRequest(
  reportId: string,
  payload: ReviewReportResolvePayload,
): Promise<ReviewReportResponse> {
  const response = await apiClient.post<ReviewReportResponse>(
    `/admin/reviews/reports/${reportId}/resolve`,
    payload,
  );
  return response.data;
}
