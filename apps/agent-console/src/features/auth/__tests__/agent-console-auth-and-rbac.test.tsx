import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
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

const supportSupervisor: UserProfile = {
  id: "sup-1",
  email: "supervisor@example.com",
  first_name: "Arjun",
  last_name: "Mehta",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["support_agent"],
  permissions: ["support:ticket:read", "support:ticket:respond"],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const customerUser: UserProfile = {
  ...supportSupervisor,
  id: "cust-1",
  email: "customer@example.com",
  roles: ["customer"],
  permissions: ["profile:read", "profile:update"],
};

function LocationDisplay(): JSX.Element {
  const location = useLocation();
  return <div data-testid="current-location">{location.pathname}</div>;
}

function TestRoutes(): JSX.Element | null {
  return (
    <>
      {useRoutes(consoleRoutes)}
      <LocationDisplay />
    </>
  );
}

function renderConsoleRoute(initialPath: string): void {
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
          <TestRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Agentic AI Console Foundation & Auth (Phase 6.0)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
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

  it("redirects unauthenticated users to /login", async () => {
    renderConsoleRoute("/");
    expect(
      await screen.findByRole("heading", { name: /ai agentic console/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("validates login form, toggles password visibility, and signs in support supervisor", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.loginRequest).mockResolvedValueOnce({
      access_token: "acc-1",
      refresh_token: "ref-1",
      token_type: "bearer",
      expires_in: 900,
    });
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(supportSupervisor);

    renderConsoleRoute("/login");

    await user.click(screen.getByRole("button", { name: /sign in to agent console/i }));
    expect(
      await screen.findByText(/please enter a valid email address/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();

    const passwordInput = screen.getByLabelText(/^password$/i);
    expect(passwordInput).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: /show password/i }));
    expect(passwordInput).toHaveAttribute("type", "text");

    await user.type(screen.getByLabelText(/email/i), "supervisor@example.com");
    await user.type(passwordInput, "Str0ng#Vault!948");
    await user.click(screen.getByRole("button", { name: /sign in to agent console/i }));

    expect(
      await screen.findByRole("heading", { name: /agent console overview/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/status: ok/i)).toBeInTheDocument();
  });

  it("enforces 403 for customers, supports mobile drawer, and signs out", async () => {
    const user = userEvent.setup();
    tokenStore.setTokens("acc-cust", "ref-cust");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(customerUser);

    renderConsoleRoute("/");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    cleanup();
    tokenStore.setTokens("acc-sup", "ref-sup");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(supportSupervisor);
    vi.mocked(authApi.logoutRequest).mockResolvedValueOnce({
      message: "Logged out successfully.",
    });

    renderConsoleRoute("/");
    expect(
      await screen.findByRole("heading", { name: /agent console overview/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /open navigation menu/i }));
    expect(screen.getByRole("dialog", { name: /mobile navigation/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /close navigation drawer/i }));

    await user.click(screen.getByRole("button", { name: /arjun mehta/i }));
    await user.click(screen.getByRole("menuitem", { name: /^sign out$/i }));

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
    });
  });
});
