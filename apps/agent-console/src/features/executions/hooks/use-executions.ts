import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  type EndpointResult,
  getToolExecutionDetailRequest,
  getToolExecutionsRequest,
} from "@/features/executions/api/executions-api";
import type {
  ToolExecutionDetail,
  ToolExecutionListParams,
  ToolExecutionListResponse,
} from "@/features/executions/types/execution.types";

export const executionKeys = {
  all: ["agent-console", "executions"] as const,
  list: (params: ToolExecutionListParams) =>
    [...executionKeys.all, "list", params] as const,
  detail: (executionId: string) =>
    [...executionKeys.all, "detail", executionId] as const,
};

export function useToolExecutions(
  params: ToolExecutionListParams,
): UseQueryResult<EndpointResult<ToolExecutionListResponse>> {
  return useQuery({
    queryKey: executionKeys.list(params),
    queryFn: () => getToolExecutionsRequest(params),
    staleTime: 30_000,
    retry: false,
  });
}

export function useToolExecutionDetail(
  executionId: string,
): UseQueryResult<EndpointResult<ToolExecutionDetail>> {
  return useQuery({
    queryKey: executionKeys.detail(executionId),
    queryFn: () => getToolExecutionDetailRequest(executionId),
    enabled: Boolean(executionId.trim()),
    staleTime: 30_000,
    retry: false,
  });
}
