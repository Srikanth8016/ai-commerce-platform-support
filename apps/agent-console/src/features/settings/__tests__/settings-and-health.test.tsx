import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
import * as auditApi from "@/features/audit-logs/api/audit-api";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as statusApi from "@/features/dashboard/api/console-status-api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
}));

vi.mock("@/features/dashboard/api/console-status-api", () => ({
  getHealthRequest: vi.fn(),
  getReadinessRequest: vi.fn(),
  getAiStatusRequest: vi.fn(),
}));

vi.mock("@/features/audit-logs/api/audit-api", () => ({
  getAuditLogsRequest: vi.fn(),
  getAuditEventDetailRequest: vi.fn(),
}));

const adminUser: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: ["admin:dashboard:read", "support:ticket:read"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const supportAgentUser: UserProfile = {
  ...adminUser,
  id: "sup-1",
  email: "support@example.com",
  roles: ["support_agent"],
  permissions: ["support:ticket:read"],
};

const customerUser: UserProfile = {
  ...adminUser,
  id: "cust-1",
  email: "customer@example.com",
  roles: ["customer"],
  permissions: ["profile:read"],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(consoleRoutes);
}

function renderRoute(initialPath: string): void {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <RoutesHarness />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Agent Console Settings & System Health (Phase 6.7)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(adminUser);
    vi.mocked(statusApi.getHealthRequest).mockResolvedValue({ status: "ok" });
    vi.mocked(statusApi.getReadinessRequest).mockResolvedValue({
      status: "ready",
      checks: { database: "ok", redis: "ok" },
    });
    vi.mocked(statusApi.getAiStatusRequest).mockResolvedValue({
      available: true,
      model: "llama-3.3-70b-versatile",
    });
    vi.mocked(auditApi.getAuditLogsRequest).mockResolvedValue({
      supported: false,
      endpoint: "/api/v1/admin/ai/audit-logs",
    });
  });

  it("renders system health components, provider status, read-only settings, and refresh control", async () => {
    const user = userEvent.setup();
    renderRoute("/settings");

    expect(
      await screen.findByRole("heading", {
        name: /settings & system health/i,
        level: 1,
      }),
    ).toBeInTheDocument();

    expect(await screen.findByText("Backend API")).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("Redis")).toBeInTheDocument();
    expect(screen.getByText("AI Provider (Groq)")).toBeInTheDocument();
    expect(screen.getByText("Configured (No Live Probe)")).toBeInTheDocument();
    expect(screen.getAllByText("Monitoring Unavailable").length).toBe(4);

    // Provider card
    expect(screen.getByText("llama-3.3-70b-versatile")).toBeInTheDocument();
    expect(
      screen.getByText(/backend operational settings api is not yet exposed/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/system activity stream requires/i),
    ).toBeInTheDocument();

    // Refresh health checks
    await user.click(
      screen.getByRole("button", { name: /refresh health checks/i }),
    );
    expect(statusApi.getHealthRequest).toHaveBeenCalledTimes(2);
    expect(statusApi.getReadinessRequest).toHaveBeenCalledTimes(2);
    expect(statusApi.getAiStatusRequest).toHaveBeenCalledTimes(2);
  });

  it("renders unhealthy component and error states accurately", async () => {
    vi.mocked(statusApi.getHealthRequest).mockRejectedValue(
      new Error("API down"),
    );
    vi.mocked(statusApi.getReadinessRequest).mockResolvedValue({
      status: "not_ready",
      checks: { database: "ok", redis: "error" },
    });
    vi.mocked(statusApi.getAiStatusRequest).mockRejectedValue(
      new Error("AI status error"),
    );

    renderRoute("/settings");

    expect(
      await screen.findByText(/liveness endpoint failed or unreachable/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/redis readiness check failed/i)).toBeInTheDocument();
    expect(
      screen.getByText(/unable to retrieve ai provider status/i),
    ).toBeInTheDocument();
  });

  it("enforces RBAC on operational settings and blocks customer accounts", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValue(supportAgentUser);
    renderRoute("/settings");

    expect(
      await screen.findByText(/operational settings are restricted to users/i),
    ).toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValue(customerUser);
    renderRoute("/settings");

    expect(
      await screen.findByText(/403 — access forbidden/i),
    ).toBeInTheDocument();
  });
});
