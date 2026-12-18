import type {
  AuditEventDetail,
  AuditListParams,
  AuditListResponse,
} from "@/features/audit-logs/types/audit.types";
import { apiClient } from "@/lib/api-client";
import { type EndpointResult, isEndpointUnavailable } from "@/lib/endpoint-utils";

export async function getAuditLogsRequest(
  params: AuditListParams,
): Promise<EndpointResult<AuditListResponse>> {
  try {
    const response = await apiClient.get<AuditListResponse>("/admin/ai/audit-logs", {
      params,
    });
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return { supported: false, endpoint: "/api/v1/admin/ai/audit-logs" };
    }
    throw error;
  }
}

export async function getAuditEventDetailRequest(
  eventId: string,
): Promise<EndpointResult<AuditEventDetail>> {
  try {
    const response = await apiClient.get<AuditEventDetail>(
      `/admin/ai/audit-logs/${encodeURIComponent(eventId)}`,
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return {
        supported: false,
        endpoint: "/api/v1/admin/ai/audit-logs/{event_id}",
      };
    }
    throw error;
  }
}
