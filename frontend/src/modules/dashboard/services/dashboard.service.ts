import { apiClient, USE_MOCKS } from "@/shared/api-client";
import { mockDb } from "@/shared/mocks/claimpilot-mock-db";
import { parseDashboardMetrics } from "../types/dashboard.schema";
import type { DashboardMetrics } from "../types/dashboard.types";

export const dashboardService = {
  async getMetrics(signal?: AbortSignal): Promise<DashboardMetrics> {
    if (USE_MOCKS) {
      return mockDb.getMetrics();
    }
    const raw = await apiClient.get<unknown>("/api/claims/metrics", { signal });
    return parseDashboardMetrics(raw);
  },
};

