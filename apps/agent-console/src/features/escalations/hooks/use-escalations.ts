import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
  type UseQueryResult,
} from "@tanstack/react-query";
import { toast } from "sonner";

import {
  assignEscalationRequest,
  getEscalationDetailRequest,
  getEscalationsListRequest,
  getSupportAgentsRequest,
  resolveEscalationRequest,
  transitionEscalationRequest,
} from "@/features/escalations/api/escalations-api";
import type {
  AssignEscalationPayload,
  EscalationDetail,
  EscalationListParams,
  EscalationListResponse,
  ResolveEscalationPayload,
  SupportAgentOption,
  TransitionEscalationPayload,
} from "@/features/escalations/types/escalation.types";
import type { EndpointResult } from "@/features/executions/api/executions-api";

export const escalationKeys = {
  all: ["agent-console", "escalations"] as const,
  list: (params: EscalationListParams) =>
    [...escalationKeys.all, "list", params] as const,
  detail: (escalationId: string) =>
    [...escalationKeys.all, "detail", escalationId] as const,
  agents: () => [...escalationKeys.all, "agents"] as const,
};

export function useEscalationsList(
  params: EscalationListParams,
): UseQueryResult<EndpointResult<EscalationListResponse>> {
  return useQuery({
    queryKey: escalationKeys.list(params),
    queryFn: () => getEscalationsListRequest(params),
    staleTime: 20_000,
    retry: false,
  });
}

export function useEscalationDetail(
  escalationId: string,
): UseQueryResult<EndpointResult<EscalationDetail>> {
  return useQuery({
    queryKey: escalationKeys.detail(escalationId),
    queryFn: () => getEscalationDetailRequest(escalationId),
    enabled: Boolean(escalationId.trim()),
    staleTime: 20_000,
    retry: false,
  });
}

export function useSupportAgents(): UseQueryResult<
  EndpointResult<SupportAgentOption[]>
> {
  return useQuery({
    queryKey: escalationKeys.agents(),
    queryFn: getSupportAgentsRequest,
    staleTime: 60_000,
    retry: false,
  });
}

export function useAssignEscalationMutation(
  escalationId: string,
): UseMutationResult<EscalationDetail, Error, AssignEscalationPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => assignEscalationRequest(escalationId, payload),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: escalationKeys.all });
      toast.success(
        `Assigned escalation to ${updated.assigned_agent_name || "agent"}.`,
      );
    },
    onError: (err) => {
      toast.error(err.message || "Failed to assign escalation.");
    },
  });
}

export function useTransitionEscalationMutation(
  escalationId: string,
): UseMutationResult<EscalationDetail, Error, TransitionEscalationPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => transitionEscalationRequest(escalationId, payload),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: escalationKeys.all });
      toast.success(`Escalation status updated to ${updated.status}.`);
    },
    onError: (err) => {
      toast.error(err.message || "Failed to update escalation status.");
    },
  });
}

export function useResolveEscalationMutation(
  escalationId: string,
): UseMutationResult<EscalationDetail, Error, ResolveEscalationPayload> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload) => resolveEscalationRequest(escalationId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: escalationKeys.all });
      toast.success("Escalation resolution recorded.");
    },
    onError: (err) => {
      toast.error(err.message || "Failed to record escalation resolution.");
    },
  });
}
