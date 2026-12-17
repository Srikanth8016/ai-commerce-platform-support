import type { JSX } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter, useLocation, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as healthApi from "@/features/dashboard/api/health.api";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/dashboard/api/health.api", () => ({
  getHealthRequest: vi.fn(),
  getReadinessRequest: vi.fn(),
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
  permissions: [
    "admin:dashboard:read",
    "admin:users:manage",
    "orders:read",
    "inventory:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const customerUser: UserProfile = {
  ...adminUser,
  id: "cust-1",
  email: "customer@example.com",
  first_name: "Asha",
  roles: ["customer"],
  permissions: ["profile:read", "profile:update"],
};

function LocationDisplay(): JSX.Element {
  const location = useLocation();
  return <div data-testid="current-location">{`${location.pathname}${location.search}`}</div>;
}

function TestRoutes(): JSX.Element | null {
  return (
    <>
      {useRoutes(adminRoutes)}
      <LocationDisplay />
    </>
  );
}

function renderAdminRoute(initialPath = "/"): void {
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

describe("Admin Web Foundation, Auth & RBAC (Phase 5.0)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.clear();
    vi.mocked(healthApi.getHealthRequest).mockResolvedValue({ status: "ok" });
    vi.mocked(healthApi.getReadinessRequest).mockResolvedValue({
      status: "ready",
      checks: { database: "ok", redis: "ok" },
    });
    vi.mocked(authApi.verifyAdminAccessRequest).mockResolvedValue({
      message: "Admin access verified.",
      user_id: "admin-1",
      roles: ["admin"],
    });
  });

  it("redirects unauthenticated users from protected route to /login", async () => {
    renderAdminRoute("/");

    expect(
      await screen.findByRole("heading", { name: /ai commerce admin/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
  });

  it("validates login form, toggles password visibility, and signs in admin user", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.loginRequest).mockResolvedValueOnce({
      access_token: "acc-1",
      refresh_token: "ref-1",
      token_type: "bearer",
      expires_in: 900,
    });
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(adminUser);

    renderAdminRoute("/login");

    // Empty submit shows validation errors
    await user.click(screen.getByRole("button", { name: /sign in to admin portal/i }));
    expect(await screen.findByText(/please enter a valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();

    // Password show/hide toggle
    const passwordInput = screen.getByLabelText(/^password$/i);
    expect(passwordInput).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: /show password/i }));
    expect(passwordInput).toHaveAttribute("type", "text");

    // Valid admin login
    await user.type(screen.getByLabelText(/email/i), "admin@example.com");
    await user.type(passwordInput, "StrongPass!123");
    await user.click(screen.getByRole("button", { name: /sign in to admin portal/i }));

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/");
    });
    expect(
      await screen.findByRole("heading", { name: /admin overview/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/status: ok/i)).toBeInTheDocument();
  });

  it("handles failed login and rejects non-admin customer login", async () => {
    const user = userEvent.setup();
    const unauthorizedError = new AxiosError(
      "Unauthorized",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 401,
        statusText: "Unauthorized",
        headers: new AxiosHeaders(),
        config: { headers: new AxiosHeaders() },
        data: { error: { code: "unauthorized", message: "Invalid email or password." } },
      },
    );
    vi.mocked(authApi.loginRequest).mockRejectedValueOnce(unauthorizedError);

    renderAdminRoute("/login");

    await user.type(screen.getByLabelText(/email/i), "wrong@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "bad-password");
    await user.click(screen.getByRole("button", { name: /sign in to admin portal/i }));

    expect(await screen.findByText(/invalid email or password/i)).toBeInTheDocument();

    // Customer role login is rejected
    vi.mocked(authApi.loginRequest).mockResolvedValueOnce({
      access_token: "acc-cust",
      refresh_token: "ref-cust",
      token_type: "bearer",
      expires_in: 900,
    });
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(customerUser);
    vi.mocked(authApi.logoutRequest).mockResolvedValueOnce({
      message: "Logged out successfully.",
    });

    await user.clear(screen.getByLabelText(/email/i));
    await user.type(screen.getByLabelText(/email/i), "customer@example.com");
    await user.click(screen.getByRole("button", { name: /sign in to admin portal/i }));

    expect(
      await screen.findByText(/restricted to administrator accounts/i),
    ).toBeInTheDocument();
    expect(authApi.logoutRequest).toHaveBeenCalled();
  });

  it("restores session, enforces 403 for customers, and supports permission-based nav & logout", async () => {
    const user = userEvent.setup();
    tokenStore.setTokens("acc-cust", "ref-cust");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(customerUser);

    renderAdminRoute("/");
    expect(
      await screen.findByRole("heading", { name: /403 — access forbidden/i }),
    ).toBeInTheDocument();

    // Now test authenticated admin session restoration + permission-based nav + logout
    cleanup();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(adminUser);
    vi.mocked(authApi.logoutRequest).mockResolvedValueOnce({
      message: "Logged out successfully.",
    });

    renderAdminRoute("/");
    expect(
      await screen.findByRole("heading", { name: /admin overview/i }),
    ).toBeInTheDocument();

    // Permission-based sidebar items: adminUser has orders:read, NOT payments:read
    const sidebar = screen.getByRole("complementary", { name: /desktop sidebar/i });
    expect(sidebar).toHaveTextContent("Orders");
    expect(sidebar).not.toHaveTextContent("Payments");

    // Mobile navigation drawer opens
    await user.click(screen.getByRole("button", { name: /open navigation menu/i }));
    expect(screen.getByRole("dialog", { name: /mobile navigation/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /close navigation drawer/i }));

    // Logout via profile menu
    await user.click(screen.getByRole("button", { name: /maya lin/i }));
    await user.click(screen.getByRole("menuitem", { name: /^sign out$/i }));

    await waitFor(() => {
      expect(screen.getByTestId("current-location")).toHaveTextContent("/login");
    });
  });

  it("renders not-found route for unknown authenticated admin paths", async () => {
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(adminUser);

    renderAdminRoute("/non-existent-admin-page");

    expect(
      await screen.findByRole("heading", { name: /page not found/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back to overview/i })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
