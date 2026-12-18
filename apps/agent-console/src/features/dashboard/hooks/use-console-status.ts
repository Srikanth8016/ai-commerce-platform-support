import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAiStatusRequest,
  getHealthRequest,
  getReadinessRequest,
  type AiStatusResponse,
  type HealthResponse,
  type ReadinessResponse,
} from "@/features/dashboard/api/console-status-api";

export const consoleKeys = {
  all: ["agent-console"] as const,
  health: () => [...consoleKeys.all, "health"] as const,
  ready: () => [...consoleKeys.all, "ready"] as const,
  aiStatus: () => [...consoleKeys.all, "ai-status"] as const,
};

export function useHealthStatus(): UseQueryResult<HealthResponse> {
  return useQuery({
    queryKey: consoleKeys.health(),
    queryFn: getHealthRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useReadinessStatus(): UseQueryResult<ReadinessResponse> {
  return useQuery({
    queryKey: consoleKeys.ready(),
    queryFn: getReadinessRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useAiStatus(): UseQueryResult<AiStatusResponse> {
  return useQuery({
    queryKey: consoleKeys.aiStatus(),
    queryFn: getAiStatusRequest,
    staleTime: 30_000,
    retry: false,
  });
}
