import { apiClient } from "@/lib/api-client";
import type {
  LoginPayload,
  MessageResponse,
  RegisterPayload,
  TokenPairResponse,
  UpdateProfilePayload,
  UserProfile,
} from "@/features/auth/types/auth.types";

export async function loginRequest(payload: LoginPayload): Promise<TokenPairResponse> {
  const response = await apiClient.post<TokenPairResponse>("/auth/login", payload);
  return response.data;
}

export async function registerRequest(payload: RegisterPayload): Promise<UserProfile> {
  const response = await apiClient.post<UserProfile>("/auth/register", payload);
  return response.data;
}

export async function refreshTokensRequest(refreshToken: string): Promise<TokenPairResponse> {
  const response = await apiClient.post<TokenPairResponse>("/auth/refresh", {
    refresh_token: refreshToken,
  });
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

export async function updateMeRequest(payload: UpdateProfilePayload): Promise<UserProfile> {
  const response = await apiClient.patch<UserProfile>("/auth/me", payload);
  return response.data;
}

export async function changePasswordRequest(payload: {
  current_password: string;
  new_password: string;
}): Promise<MessageResponse> {
  const response = await apiClient.post<MessageResponse>("/auth/change-password", payload);
  return response.data;
}

export async function deleteAccountRequest(password: string): Promise<MessageResponse> {
  const response = await apiClient.delete<MessageResponse>("/auth/me", {
    data: { password },
  });
  return response.data;
}
