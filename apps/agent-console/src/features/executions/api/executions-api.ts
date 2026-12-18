import type {
  ToolExecutionDetail,
  ToolExecutionListParams,
  ToolExecutionListResponse,
} from "@/features/executions/types/execution.types";
import { apiClient } from "@/lib/api-client";
import { type EndpointResult, isEndpointUnavailable } from "@/lib/endpoint-utils";

export type { EndpointResult };

/**
 * Fetches tool execution records from `/api/v1/admin/ai/executions`.
 * Returns `{ supported: false }` when the backend has not yet exposed the endpoint.
 */
export async function getToolExecutionsRequest(
  params: ToolExecutionListParams,
): Promise<EndpointResult<ToolExecutionListResponse>> {
  try {
    const response = await apiClient.get<ToolExecutionListResponse>(
      "/admin/ai/executions",
      { params },
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return { supported: false, endpoint: "/api/v1/admin/ai/executions" };
    }
    throw error;
  }
}

/**
 * Fetches a single tool execution detail and trace from `/api/v1/admin/ai/executions/{executionId}`.
 * Returns `{ supported: false }` when the backend has not yet exposed the endpoint.
 */
export async function getToolExecutionDetailRequest(
  executionId: string,
): Promise<EndpointResult<ToolExecutionDetail>> {
  try {
    const response = await apiClient.get<ToolExecutionDetail>(
      `/admin/ai/executions/${encodeURIComponent(executionId)}`,
    );
    return { supported: true, data: response.data };
  } catch (error) {
    if (isEndpointUnavailable(error)) {
      return {
        supported: false,
        endpoint: "/api/v1/admin/ai/executions/{execution_id}",
      };
    }
    throw error;
  }
}
