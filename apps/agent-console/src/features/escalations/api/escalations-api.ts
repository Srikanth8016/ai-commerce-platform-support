import type {
  AssignEscalationPayload,
  EscalationDetail,
  EscalationListParams,
  EscalationListResponse,
  ResolveEscalationPayload,
  SupportAgentOption,
  TransitionEscalationPayload,
} from "@/features/escalations/types/escalation.types";
import { apiClient } from "@/lib/api-client";
import { type EndpointResult, isEndpointUnavailable } from "@/lib/endpoint-utils";

export async function getEscalationsListRequest(
  params: EscalationListParams,
): Promise<EndpointResult<EscalationListResponse>> {
  try {
    const response = await apiClient.get<EscalationListResponse>(
      "/admin/ai/escalations",
      { params },
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return { supported: false, endpoint: "/api/v1/admin/ai/escalations" };
    }
    throw error;
  }
}

export async function getEscalationDetailRequest(
  escalationId: string,
): Promise<EndpointResult<EscalationDetail>> {
  try {
    const response = await apiClient.get<EscalationDetail>(
      `/admin/ai/escalations/${encodeURIComponent(escalationId)}`,
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return {
        supported: false,
        endpoint: "/api/v1/admin/ai/escalations/{escalation_id}",
      };
    }
    throw error;
  }
}

export async function getSupportAgentsRequest(): Promise<
  EndpointResult<SupportAgentOption[]>
> {
  try {
    const response = await apiClient.get<SupportAgentOption[]>(
      "/admin/ai/escalations/agents",
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return {
        supported: false,
        endpoint: "/api/v1/admin/ai/escalations/agents",
      };
    }
    throw error;
  }
}

export async function assignEscalationRequest(
  escalationId: string,
  payload: AssignEscalationPayload,
): Promise<EscalationDetail> {
  const response = await apiClient.post<EscalationDetail>(
    `/admin/ai/escalations/${encodeURIComponent(escalationId)}/assign`,
    payload,
  );
  return response.data;
}

export async function transitionEscalationRequest(
  escalationId: string,
  payload: TransitionEscalationPayload,
): Promise<EscalationDetail> {
  const response = await apiClient.post<EscalationDetail>(
    `/admin/ai/escalations/${encodeURIComponent(escalationId)}/transition`,
    payload,
  );
  return response.data;
}

export async function resolveEscalationRequest(
  escalationId: string,
  payload: ResolveEscalationPayload,
): Promise<EscalationDetail> {
  const response = await apiClient.post<EscalationDetail>(
    `/admin/ai/escalations/${encodeURIComponent(escalationId)}/resolve`,
    payload,
  );
  return response.data;
}
