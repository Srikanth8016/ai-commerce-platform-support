import { apiClient } from "@/lib/api-client";
import type {
  AiChatRequest,
  AiChatResponse,
  AiConversationDetail,
  AiConversationSummary,
  AiStatusResponse,
} from "@/features/ai-assistant/types/assistant.types";

export async function getAiStatusRequest(): Promise<AiStatusResponse> {
  const response = await apiClient.get<AiStatusResponse>("/ai/status");
  return response.data;
}

export async function sendAiChatMessageRequest(
  payload: AiChatRequest,
): Promise<AiChatResponse> {
  const response = await apiClient.post<AiChatResponse>("/ai/chat", payload, {
    timeout: 45_000,
  });
  return response.data;
}

export async function listAiConversationsRequest(): Promise<AiConversationSummary[]> {
  const response = await apiClient.get<AiConversationSummary[]>("/ai/conversations");
  return response.data;
}

export async function getAiConversationRequest(
  conversationId: string,
): Promise<AiConversationDetail> {
  const response = await apiClient.get<AiConversationDetail>(
    `/ai/conversations/${conversationId}`,
  );
  return response.data;
}
