import type {
  AiConversationDetail,
  AiConversationSummary,
} from "@/features/conversations/types/conversation.types";
import { apiClient } from "@/lib/api-client";

/**
 * Lists AI conversations owned by the currently authenticated user.
 * Note: Backend does not yet expose a cross-customer `/api/v1/admin/ai/conversations` endpoint.
 */
export async function listOwnConversationsRequest(): Promise<AiConversationSummary[]> {
  const response = await apiClient.get<AiConversationSummary[]>("/ai/conversations");
  return response.data;
}

/**
 * Fetches full message history for a single AI conversation owned by the
 * currently authenticated user (`GET /api/v1/ai/conversations/{conversation_id}`).
 */
export async function getOwnConversationDetailRequest(
  conversationId: string,
): Promise<AiConversationDetail> {
  const response = await apiClient.get<AiConversationDetail>(
    `/ai/conversations/${encodeURIComponent(conversationId)}`,
  );
  return response.data;
}
