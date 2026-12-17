import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import { verifyAdminAccessRequest } from "@/features/auth/api/auth.api";
import type { RoleAccessTestResponse } from "@/features/auth/types/auth.types";
import {
  getHealthRequest,
  getReadinessRequest,
  type HealthResponse,
  type ReadinessResponse,
} from "@/features/dashboard/api/health.api";

export const systemKeys = {
  all: ["system"] as const,
  health: () => [...systemKeys.all, "health"] as const,
  ready: () => [...systemKeys.all, "ready"] as const,
  adminVerify: () => [...systemKeys.all, "admin-verify"] as const,
};

export function useHealthStatus(): UseQueryResult<HealthResponse> {
  return useQuery({
    queryKey: systemKeys.health(),
    queryFn: getHealthRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useReadinessStatus(): UseQueryResult<ReadinessResponse> {
  return useQuery({
    queryKey: systemKeys.ready(),
    queryFn: getReadinessRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useVerifyAdminAccess(): UseQueryResult<RoleAccessTestResponse> {
  return useQuery({
    queryKey: systemKeys.adminVerify(),
    queryFn: verifyAdminAccessRequest,
    staleTime: 5 * 60_000,
    retry: false,
  });
}
