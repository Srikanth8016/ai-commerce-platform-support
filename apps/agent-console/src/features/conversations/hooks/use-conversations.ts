import { useQuery, type UseQueryResult } from "@tanstack/react-query";

import {
  getOwnConversationDetailRequest,
  listOwnConversationsRequest,
} from "@/features/conversations/api/conversations-api";
import type {
  AiConversationDetail,
  AiConversationSummary,
} from "@/features/conversations/types/conversation.types";

export const conversationKeys = {
  all: ["agent-console", "conversations"] as const,
  list: () => [...conversationKeys.all, "list"] as const,
  detail: (conversationId: string) =>
    [...conversationKeys.all, "detail", conversationId] as const,
};

export function useConversationsList(): UseQueryResult<AiConversationSummary[]> {
  return useQuery({
    queryKey: conversationKeys.list(),
    queryFn: listOwnConversationsRequest,
    staleTime: 30_000,
    retry: false,
  });
}

export function useConversationDetail(
  conversationId: string,
): UseQueryResult<AiConversationDetail> {
  return useQuery({
    queryKey: conversationKeys.detail(conversationId),
    queryFn: () => getOwnConversationDetailRequest(conversationId),
    enabled: Boolean(conversationId.trim()),
    staleTime: 30_000,
    retry: false,
  });
}
