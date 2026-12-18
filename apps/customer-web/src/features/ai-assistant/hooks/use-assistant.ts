import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
  type UseQueryResult,
} from "@tanstack/react-query";
import { toast } from "sonner";

import {
  getAiConversationRequest,
  getAiStatusRequest,
  listAiConversationsRequest,
  sendAiChatMessageRequest,
} from "@/features/ai-assistant/api/assistant-api";
import type {
  AiChatRequest,
  AiChatResponse,
  AiConversationDetail,
  AiConversationSummary,
  AiStatusResponse,
} from "@/features/ai-assistant/types/assistant.types";
import { extractApiError } from "@/lib/api-client";

export const aiKeys = {
  all: ["ai"] as const,
  status: () => [...aiKeys.all, "status"] as const,
  conversations: () => [...aiKeys.all, "conversations"] as const,
  conversation: (conversationId: string) =>
    [...aiKeys.all, "conversation", conversationId] as const,
};

export function useAiStatus(): UseQueryResult<AiStatusResponse> {
  return useQuery({
    queryKey: aiKeys.status(),
    queryFn: getAiStatusRequest,
    staleTime: 60_000,
    retry: false,
  });
}

export function useAiConversations(
  enabled = true,
): UseQueryResult<AiConversationSummary[]> {
  return useQuery({
    queryKey: aiKeys.conversations(),
    queryFn: listAiConversationsRequest,
    enabled,
    retry: false,
  });
}

export function useAiConversation(
  conversationId: string | null,
): UseQueryResult<AiConversationDetail> {
  return useQuery({
    queryKey: aiKeys.conversation(conversationId ?? ""),
    queryFn: () => getAiConversationRequest(conversationId ?? ""),
    enabled: Boolean(conversationId),
    retry: false,
  });
}

export function useSendAiMessage(): UseMutationResult<
  AiChatResponse,
  unknown,
  AiChatRequest
> {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: AiChatRequest) => sendAiChatMessageRequest(payload),
    onSuccess: (data) => {
      void queryClient.invalidateQueries({ queryKey: aiKeys.conversations() });
      void queryClient.invalidateQueries({
        queryKey: aiKeys.conversation(data.conversation_id),
      });
    },
    onError: (error) => {
      const detail = extractApiError(error);
      toast.error(detail.message || "Unable to get a response from the AI assistant.");
    },
  });
}
