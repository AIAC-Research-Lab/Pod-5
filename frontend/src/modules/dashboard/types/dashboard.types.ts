export interface DashboardMetrics {
  totalClaims: number;
  approvedClaims: number;
  rejectedClaims: number;
  pendingClaims: number;
  totalClaimedAmount: number;
  totalNetPayable: number;
  claimsByRiskLevel: Record<string, number>;
  claimsByDecision: Record<string, number>;
}

