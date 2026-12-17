import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

const supportFullUser: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: [
    "admin:dashboard:read",
    "support:ticket:read",
    "support:ticket:respond",
    "orders:read",
    "returns:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const supportReadOnlyUser: UserProfile = {
  ...supportFullUser,
  id: "agent-readonly",
  permissions: ["admin:dashboard:read", "support:ticket:read"],
};

const noSupportUser: UserProfile = {
  ...supportFullUser,
  id: "no-support",
  permissions: ["admin:dashboard:read"],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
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

describe("Admin Support Ticket Management (Phase 5.8)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
  });

  it("renders honest backend-gap notice and permission readiness on /support", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(supportFullUser);
    renderRoute("/support");

    expect(
      await screen.findByRole("heading", { name: /^support tickets$/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/support ticket backend apis not yet implemented/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/respond permission active/i)).toBeInTheDocument();
    expect(
      screen.getAllByRole("link", { name: /^orders$/i }).length,
    ).toBeGreaterThanOrEqual(2);

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(supportReadOnlyUser);
    renderRoute("/support");

    expect(await screen.findByText(/read-only access/i)).toBeInTheDocument();
  });

  it("renders honest unavailable state on /support/:ticketId", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(supportFullUser);
    renderRoute("/support/TKT-1001");

    expect(await screen.findByText(/ticket tkt-1001/i)).toBeInTheDocument();
    expect(
      screen.getByText(/support ticket detail, customer reply, internal note/i),
    ).toBeInTheDocument();
  });

  it("enforces support:ticket:read route guard", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(noSupportUser);
    renderRoute("/support");

    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();
  });
});
