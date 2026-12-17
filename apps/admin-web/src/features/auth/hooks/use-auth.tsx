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
  isAdmin: boolean;
  isLoading: boolean;
  hasPermission: (permission: PermissionName) => boolean;
  login: (payload: LoginPayload) => Promise<UserProfile>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshProfile: () => Promise<UserProfile | null>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

function checkIsAdmin(user: UserProfile | null): boolean {
  if (!user) return false;
  return (
    user.roles.includes("admin") ||
    user.permissions.includes("admin:dashboard:read")
  );
}

export function AuthProvider({ children }: { children: React.ReactNode }): React.JSX.Element {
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

  const refreshProfile = React.useCallback(async (): Promise<UserProfile | null> => {
    if (!tokenStore.getAccessToken()) {
      setUser(null);
      return null;
    }
    try {
      const profile = await getMeRequest();
      setUser(profile);
      return profile;
    } catch {
      clearSession();
      return null;
    }
  }, [clearSession]);

  React.useEffect(() => {
    let active = true;
    async function restoreSession(): Promise<void> {
      if (!tokenStore.getAccessToken()) {
        if (active) {
          setIsLoading(false);
        }
        return;
      }
      try {
        const profile = await getMeRequest();
        if (active) {
          setUser(profile);
        }
      } catch {
        if (active) {
          clearSession();
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }
    void restoreSession();
    return () => {
      active = false;
    };
  }, [clearSession]);

  const login = React.useCallback(async (payload: LoginPayload): Promise<UserProfile> => {
    const tokens = await loginRequest(payload);
    tokenStore.setTokens(tokens.access_token, tokens.refresh_token);
    const profile = await getMeRequest();
    setUser(profile);
    return profile;
  }, []);

  const logout = React.useCallback(async (): Promise<void> => {
    const refreshToken = tokenStore.getRefreshToken();
    try {
      if (refreshToken) {
        await logoutRequest(refreshToken);
      }
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const logoutAll = React.useCallback(async (): Promise<void> => {
    try {
      if (tokenStore.getAccessToken()) {
        await logoutAllRequest();
      }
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
      isAuthenticated: user !== null,
      isAdmin: checkIsAdmin(user),
      isLoading,
      hasPermission,
      login,
      logout,
      logoutAll,
      refreshProfile,
    }),
    [user, isLoading, hasPermission, login, logout, logoutAll, refreshProfile],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
