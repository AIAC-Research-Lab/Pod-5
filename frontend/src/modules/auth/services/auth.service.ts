import {
  apiClient,
  clearAccessToken,
  getAccessToken,
  setAccessToken,
  USE_MOCKS,
} from "@/shared/api-client";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { mockDb } from "@/shared/mocks/claimpilot-mock-db";
import { track } from "@/shared/services/analytics";
import {
  parseAuthTokenPayload,
  parseUserProfile,
} from "../types/auth.schema";
import type {
  AuthTokenPayload,
  LoginCredentials,
  UserProfile,
} from "../types/auth.types";

export const authService = {
  async login(credentials: LoginCredentials): Promise<AuthTokenPayload> {
    if (USE_MOCKS) {
      const payload = mockDb.login(credentials.email, credentials.password);
      setAccessToken(payload.accessToken);
      track(ANALYTICS_EVENTS.AUTH_LOGIN_SUCCESS, { role: payload.user.role });
      return payload;
    }

    const raw = await apiClient.post<unknown>("/api/auth/login", credentials, {
      replaySafe: false,
    });
    const parsed = parseAuthTokenPayload(raw);
    setAccessToken(parsed.accessToken);
    track(ANALYTICS_EVENTS.AUTH_LOGIN_SUCCESS, { role: parsed.user.role });
    return parsed;
  },

  async getMe(signal?: AbortSignal): Promise<UserProfile> {
    const token = getAccessToken();
    if (!token) {
      throw new Error("No active authentication token.");
    }
    if (USE_MOCKS) {
      return mockDb.getMe(token);
    }
    const raw = await apiClient.get<unknown>("/api/auth/me", { signal });
    return parseUserProfile(raw);
  },

  logout(): void {
    clearAccessToken();
    track(ANALYTICS_EVENTS.AUTH_LOGOUT);
  },
};

