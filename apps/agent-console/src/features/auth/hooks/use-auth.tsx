import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  getMeRequest,
  loginRequest,
  logoutAllRequest,
  logoutRequest,
} from "@/features/auth/api/auth.api";
import type {
  LoginPayload,
  PermissionName,
  UserProfile,
} from "@/features/auth/types/auth.types";
import { setSessionExpiredListener, tokenStore } from "@/lib/api-client";

interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isConsoleAuthorized: boolean;
  isLoading: boolean;
  hasPermission: (permission: PermissionName) => boolean;
  login: (payload: LoginPayload) => Promise<UserProfile>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

function checkConsoleAuthorized(user: UserProfile | null): boolean {
  if (!user) return false;
  return (
    user.roles.includes("admin") ||
    user.roles.includes("support_agent") ||
    user.permissions.includes("admin:dashboard:read") ||
    user.permissions.includes("support:ticket:read")
  );
}

export function AuthProvider({
  children,
}: {
  children: React.ReactNode;
}): React.JSX.Element {
  const queryClient = useQueryClient();
  const [user, setUser] = React.useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = React.useState<boolean>(true);

  const clearSession = React.useCallback(() => {
    tokenStore.clear();
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  React.useEffect(() => {
    setSessionExpiredListener(clearSession);
    return () => {
      setSessionExpiredListener(null);
    };
  }, [clearSession]);

  React.useEffect(() => {
    let active = true;
    async function restoreSession(): Promise<void> {
      if (!tokenStore.getAccessToken()) {
        if (active) setIsLoading(false);
        return;
      }
      try {
        const profile = await getMeRequest();
        if (active) setUser(profile);
      } catch {
        if (active) clearSession();
      } finally {
        if (active) setIsLoading(false);
      }
    }
    void restoreSession();
    return () => {
      active = false;
    };
  }, [clearSession]);

  const login = React.useCallback(
    async (payload: LoginPayload): Promise<UserProfile> => {
      const tokens = await loginRequest(payload);
      tokenStore.setTokens(tokens.access_token, tokens.refresh_token);
      try {
        const profile = await getMeRequest();
        if (!checkConsoleAuthorized(profile)) {
          try {
            await logoutRequest(tokens.refresh_token);
          } catch {
            // Best-effort revocation
          }
          clearSession();
          throw new Error(
            "Access restricted to authorized administrators and support supervisors.",
          );
        }
        setUser(profile);
        return profile;
      } catch (error) {
        clearSession();
        throw error;
      }
    },
    [clearSession],
  );

  const logout = React.useCallback(async (): Promise<void> => {
    const refreshToken = tokenStore.getRefreshToken();
    try {
      if (refreshToken) {
        await logoutRequest(refreshToken);
      }
    } catch {
      // Clear local session regardless
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const logoutAll = React.useCallback(async (): Promise<void> => {
    try {
      await logoutAllRequest();
    } catch {
      // Clear local session regardless
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const hasPermission = React.useCallback(
    (permission: PermissionName): boolean => {
      if (!user) return false;
      return user.permissions.includes(permission);
    },
    [user],
  );

  const value = React.useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isConsoleAuthorized: checkConsoleAuthorized(user),
      isLoading,
      hasPermission,
      login,
      logout,
      logoutAll,
    }),
    [user, isLoading, hasPermission, login, logout, logoutAll],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
