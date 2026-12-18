import { apiClient } from "@/lib/api-client";

export interface HealthResponse {
  status: "ok";
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  checks: {
    database: "ok" | "error";
    redis: "ok" | "error";
  };
}

export interface AiStatusResponse {
  available: boolean;
  model: string | null;
}

export async function getHealthRequest(): Promise<HealthResponse> {
  const response = await apiClient.get<HealthResponse>("/health");
  return response.data;
}

export async function getReadinessRequest(): Promise<ReadinessResponse> {
  const response = await apiClient.get<ReadinessResponse>("/ready");
  return response.data;
}

export async function getAiStatusRequest(): Promise<AiStatusResponse> {
  const response = await apiClient.get<AiStatusResponse>("/ai/status");
  return response.data;
}
