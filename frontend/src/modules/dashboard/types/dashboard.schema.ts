import { ApiError } from "@/shared/api-client";
import type { DashboardMetrics } from "./dashboard.types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asCountMap(raw: unknown): Record<string, number> {
  if (!isRecord(raw)) return {};
  const map: Record<string, number> = {};
  for (const [k, v] of Object.entries(raw)) {
    if (typeof v === "number" && Number.isFinite(v)) {
      map[k] = v;
    }
  }
  return map;
}

export function parseDashboardMetrics(raw: unknown): DashboardMetrics {
  if (!isRecord(raw)) {
    throw new ApiError(
      "Expected DashboardMetricsResponse object from API.",
      500,
      "CONTRACT_DRIFT",
    );
  }
  return {
    totalClaims: Number(raw.total_claims ?? 0),
    approvedClaims: Number(raw.approved_claims ?? 0),
    rejectedClaims: Number(raw.rejected_claims ?? 0),
    pendingClaims: Number(raw.pending_claims ?? 0),
    totalClaimedAmount: Number(raw.total_claimed_amount ?? 0),
    totalNetPayable: Number(raw.total_net_payable ?? 0),
    claimsByRiskLevel: asCountMap(raw.claims_by_risk_level),
    claimsByDecision: asCountMap(raw.claims_by_decision),
  };
}

