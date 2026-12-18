import type {
  LoginPayload,
  MessageResponse,
  TokenPairResponse,
  UserProfile,
} from "@/features/auth/types/auth.types";
import { apiClient } from "@/lib/api-client";

export async function loginRequest(payload: LoginPayload): Promise<TokenPairResponse> {
  const response = await apiClient.post<TokenPairResponse>("/auth/login", payload);
  return response.data;
}

export async function logoutRequest(refreshToken: string): Promise<MessageResponse> {
  const response = await apiClient.post<MessageResponse>("/auth/logout", {
    refresh_token: refreshToken,
  });
  return response.data;
}

export async function logoutAllRequest(): Promise<MessageResponse> {
  const response = await apiClient.post<MessageResponse>("/auth/logout-all");
  return response.data;
}

export async function getMeRequest(): Promise<UserProfile> {
  const response = await apiClient.get<UserProfile>("/auth/me");
  return response.data;
}
