import type {
  AdminReviewSummaryResponse,
  AiServiceStatusResponse,
  ReturnCountSummary,
  ShipmentSummaryResponse,
} from "@/features/analytics/types/analytics.types";
import { apiClient } from "@/lib/api-client";

export async function getShipmentSummaryRequest(): Promise<ShipmentSummaryResponse> {
  const response = await apiClient.get<ShipmentSummaryResponse>(
    "/admin/shipments/summary",
  );
  return response.data;
}

export async function getReviewSummaryRequest(): Promise<AdminReviewSummaryResponse> {
  const response = await apiClient.get<AdminReviewSummaryResponse>(
    "/admin/reviews/summary",
  );
  return response.data;
}

export async function getReturnCountSummaryRequest(): Promise<ReturnCountSummary> {
  const response = await apiClient.get<ReturnCountSummary>("/admin/returns", {
    params: { limit: 1, offset: 0 },
  });
  return response.data;
}

export async function getAiServiceStatusRequest(): Promise<AiServiceStatusResponse> {
  const response = await apiClient.get<AiServiceStatusResponse>("/ai/status");
  return response.data;
}
