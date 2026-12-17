import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  getMeRequest,
  loginRequest,
  logoutAllRequest,
  logoutRequest,
  registerRequest,
} from "@/features/auth/api/auth.api";
import {
  getStoredGuestToken,
  mergeGuestCartRequest,
} from "@/features/cart/api/cart.api";
import { cartKeys } from "@/features/cart/hooks/use-cart";
import type {
  LoginPayload,
  RegisterPayload,
  UserProfile,
} from "@/features/auth/types/auth.types";
import { setSessionExpiredListener, tokenStore } from "@/lib/api-client";

interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<UserProfile>;
  register: (payload: RegisterPayload) => Promise<UserProfile>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshProfile: () => Promise<UserProfile | null>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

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

  const login = React.useCallback(
    async (payload: LoginPayload): Promise<UserProfile> => {
      const tokens = await loginRequest(payload);
      tokenStore.setTokens(tokens.access_token, tokens.refresh_token);
      const guestToken = getStoredGuestToken();
      if (guestToken) {
        try {
          await mergeGuestCartRequest(guestToken);
          void queryClient.invalidateQueries({ queryKey: cartKeys.all });
        } catch {
          // Best-effort merge; do not block login if guest cart expired or was empty.
        }
      }
      const profile = await getMeRequest();
      setUser(profile);
      return profile;
    },
    [queryClient],
  );

  const register = React.useCallback(async (payload: RegisterPayload): Promise<UserProfile> => {
    return await registerRequest(payload);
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

  const value = React.useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: user !== null,
      isLoading,
      login,
      register,
      logout,
      logoutAll,
      refreshProfile,
    }),
    [user, isLoading, login, register, logout, logoutAll, refreshProfile],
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
