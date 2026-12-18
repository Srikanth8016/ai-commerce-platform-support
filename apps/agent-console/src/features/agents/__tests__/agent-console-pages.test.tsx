import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { consoleRoutes } from "@/app/router";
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

describe("Agentic AI Console Registry & Pages (Phases 6.0 & 6.1)", () => {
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
  });

  it("renders live AI status, search, filters, refresh, and empty state on /agents", async () => {
    const user = userEvent.setup();
    renderRoute("/agents");

    expect(
      await screen.findByRole("heading", { name: /agent registry/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/active \(live\)/i)).toBeInTheDocument();
    expect(screen.getByText(/shopping agent/i)).toBeInTheDocument();
    expect(screen.getByText(/supervisor agent/i)).toBeInTheDocument();

    // Refresh registry
    await user.click(screen.getByRole("button", { name: /refresh registry/i }));
    expect(statusApi.getAiStatusRequest).toHaveBeenCalledTimes(2);

    // Search filter + empty state
    await user.type(screen.getByLabelText(/search agents/i), "nonexistent-agent");
    expect(screen.getByText(/no matching agent specifications/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /clear filters/i }));
    expect(screen.getByText(/shopping agent/i)).toBeInTheDocument();

    // Filter by type
    await user.selectOptions(
      screen.getByLabelText(/filter by agent type/i),
      "LangGraph Orchestrator",
    );
    expect(screen.getByText(/supervisor agent/i)).toBeInTheDocument();
    expect(screen.queryByText(/shopping agent/i)).not.toBeInTheDocument();
  });

  it("renders tabbed agent detail specification without fake save buttons or secrets", async () => {
    const user = userEvent.setup();
    renderRoute("/agents/shopping-agent");

    expect(
      await screen.findByRole("heading", { name: /shopping agent/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /capabilities/i }));
    expect(screen.getByText(/catalog search/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /^tools$/i }));
    expect(screen.getByText(/\/api\/v1\/admin\/ai\/tools/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /execution history/i }));
    expect(screen.getByText(/\/api\/v1\/admin\/ai\/executions/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /configuration/i }));
    expect(await screen.findByText("llama-3.3-70b-versatile")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /save/i })).not.toBeInTheDocument();

    cleanup();
    renderRoute("/agents/non-existent");
    expect(
      await screen.findByText(/agent specification not found/i),
    ).toBeInTheDocument();
  });

  it("renders honest conversations directory and detail states", async () => {
    renderRoute("/conversations");

    expect(
      await screen.findByRole("heading", { name: /ai conversations/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/admin conversations listing endpoint is not yet exposed/i),
    ).toBeInTheDocument();

    cleanup();
    renderRoute("/conversations/conv-123");
    expect(await screen.findByText(/conversation conv-123/i)).toBeInTheDocument();
  });
});
