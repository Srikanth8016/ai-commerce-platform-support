import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAiServiceStatusRequest,
  getReturnCountSummaryRequest,
  getReviewSummaryRequest,
  getShipmentSummaryRequest,
} from "@/features/analytics/api/analytics-api";
import type {
  AdminReviewSummaryResponse,
  AiServiceStatusResponse,
  ReturnCountSummary,
  ShipmentSummaryResponse,
} from "@/features/analytics/types/analytics.types";

export const analyticsKeys = {
  all: ["admin-analytics"] as const,
  shipmentSummary: () => [...analyticsKeys.all, "shipment-summary"] as const,
  reviewSummary: () => [...analyticsKeys.all, "review-summary"] as const,
  returnCount: () => [...analyticsKeys.all, "return-count"] as const,
  aiStatus: () => [...analyticsKeys.all, "ai-status"] as const,
};

export function useShipmentSummary(
  enabled: boolean,
): UseQueryResult<ShipmentSummaryResponse> {
  return useQuery({
    queryKey: analyticsKeys.shipmentSummary(),
    queryFn: getShipmentSummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function useReviewSummary(
  enabled: boolean,
): UseQueryResult<AdminReviewSummaryResponse> {
  return useQuery({
    queryKey: analyticsKeys.reviewSummary(),
    queryFn: getReviewSummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function useReturnCountSummary(
  enabled: boolean,
): UseQueryResult<ReturnCountSummary> {
  return useQuery({
    queryKey: analyticsKeys.returnCount(),
    queryFn: getReturnCountSummaryRequest,
    enabled,
    staleTime: 60_000,
  });
}

export function useAiServiceStatus(): UseQueryResult<AiServiceStatusResponse> {
  return useQuery({
    queryKey: analyticsKeys.aiStatus(),
    queryFn: getAiServiceStatusRequest,
    staleTime: 60_000,
    retry: false,
  });
}
