import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getAuditEventDetailRequest,
  getAuditLogsRequest,
} from "@/features/audit-logs/api/audit-api";
import type {
  AuditEventDetail,
  AuditListParams,
  AuditListResponse,
} from "@/features/audit-logs/types/audit.types";
import type { EndpointResult } from "@/features/executions/api/executions-api";

export const auditKeys = {
  all: ["agent-console", "audit-logs"] as const,
  list: (params: AuditListParams) =>
    [...auditKeys.all, "list", params] as const,
  detail: (eventId: string) => [...auditKeys.all, "detail", eventId] as const,
};

export function useAuditLogs(
  params: AuditListParams,
): UseQueryResult<EndpointResult<AuditListResponse>> {
  return useQuery({
    queryKey: auditKeys.list(params),
    queryFn: () => getAuditLogsRequest(params),
    staleTime: 30_000,
    retry: false,
  });
}

export function useAuditEventDetail(
  eventId: string,
): UseQueryResult<EndpointResult<AuditEventDetail>> {
  return useQuery({
    queryKey: auditKeys.detail(eventId),
    queryFn: () => getAuditEventDetailRequest(eventId),
    enabled: Boolean(eventId.trim()),
    staleTime: 30_000,
    retry: false,
  });
}
