"use client";

import * as React from "react";
import { getAccessToken } from "@/shared/api-client";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { track } from "@/shared/services/analytics";
import { authService } from "../services/auth.service";
import type { LoginCredentials, UserProfile } from "../types/auth.types";

interface AuthContextValue {
  user: UserProfile | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (credentials: LoginCredentials) => Promise<UserProfile>;
  logout: () => void;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  const [user, setUser] = React.useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);

  React.useEffect(() => {
    const controller = new AbortController();

    async function hydrateSession(): Promise<void> {
      const token = getAccessToken();
      if (!token) {
        setIsLoading(false);
        return;
      }
      try {
        const profile = await authService.getMe(controller.signal);
        if (!controller.signal.aborted) {
          setUser(profile);
        }
      } catch {
        if (!controller.signal.aborted) {
          authService.logout();
          setUser(null);
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }

    void hydrateSession();
    return () => controller.abort();
  }, []);

  const login = React.useCallback(async (credentials: LoginCredentials) => {
    try {
      const payload = await authService.login(credentials);
      setUser(payload.user);
      return payload.user;
    } catch (err) {
      track(ANALYTICS_EVENTS.AUTH_LOGIN_FAILURE, {
        reason: err instanceof Error ? err.message : "unknown",
      });
      throw err;
    }
  }, []);

  const logout = React.useCallback(() => {
    authService.logout();
    setUser(null);
  }, []);

  const value = React.useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: user !== null,
      login,
      logout,
    }),
    [user, isLoading, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}

