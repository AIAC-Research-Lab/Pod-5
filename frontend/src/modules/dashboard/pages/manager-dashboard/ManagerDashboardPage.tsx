"use client";

import * as React from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  CheckCircle2,
  Clock,
  DollarSign,
  FileStack,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { claimsService, type ClaimHistoryRecord } from "@/modules/claims";
import { EmptyState } from "@/shared/components/EmptyState";
import { ErrorState } from "@/shared/components/ErrorState";
import { StatusBadge } from "@/shared/components/StatusBadge";
import { APP_ROUTES } from "@/shared/constants/routes";
import { formatCurrency, formatDamageType } from "@/shared/utils/format";
import { dashboardService } from "../../services/dashboard.service";
import type { DashboardMetrics } from "../../types/dashboard.types";

const RISK_COLORS: Record<string, string> = {
  LOW: "#22C55E",
  MEDIUM: "#F59E0B",
  HIGH: "#EF4444",
  CRITICAL: "#DC2626",
};

const DECISION_COLORS: Record<string, string> = {
  APPROVED: "#22C55E",
  REJECTED: "#EF4444",
  PENDING: "#00B7FF",
};

const CHART_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "var(--popover)",
  borderColor: "var(--border)",
  color: "var(--popover-foreground)",
  borderRadius: "0.5rem",
  fontSize: "12px",
};

export function ManagerDashboardPage(): React.ReactElement {
  const [metrics, setMetrics] = React.useState<DashboardMetrics | null>(null);
  const [recentClaims, setRecentClaims] = React.useState<ClaimHistoryRecord[]>(
    [],
  );
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  React.useEffect(() => {
    const controller = new AbortController();

    async function loadDashboard(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const [metricsData, historyData] = await Promise.all([
          dashboardService.getMetrics(controller.signal),
          claimsService.getHistory(12, controller.signal),
        ]);
        if (!controller.signal.aborted) {
          setMetrics(metricsData);
          setRecentClaims(historyData);
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load dashboard metrics.",
        );
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }

    void loadDashboard();
    return () => controller.abort();
  }, [reloadTick]);

  const riskChartData = React.useMemo(() => {
    if (!metrics) return [];
    return Object.entries(metrics.claimsByRiskLevel).map(([name, value]) => ({
      name,
      value,
    }));
  }, [metrics]);

  const decisionChartData = React.useMemo(() => {
    if (!metrics) return [];
    return Object.entries(metrics.claimsByDecision).map(([name, value]) => ({
      name,
      value,
    }));
  }, [metrics]);

  const pendingQueue = React.useMemo(
    () => recentClaims.filter((c) => c.finalDecision === "PENDING"),
    [recentClaims],
  );

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-9 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-72 w-full" />
        </div>
      </div>
    );
  }

  if (error || !metrics) {
    return (
      <ErrorState
        message={error ?? "Unable to load manager dashboard."}
        onRetry={() => setReloadTick((t) => t + 1)}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Claims Intelligence Overview
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Live adjudication volume, fraud risk distribution, and HITL queue.
          </p>
        </div>
        <Link href={APP_ROUTES.CLAIM_HISTORY}>
          <Button variant="outline" size="sm">
            View Full Ledger
          </Button>
        </Link>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">
              Total Claims
            </CardTitle>
            <FileStack className="h-4 w-4 text-primary" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <p className="font-mono text-2xl font-semibold tabular-nums">
              {metrics.totalClaims}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {metrics.approvedClaims} approved · {metrics.rejectedClaims}{" "}
              rejected
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">
              Awaiting HITL Review
            </CardTitle>
            <Clock className="h-4 w-4 text-amber-500" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <p className="font-mono text-2xl font-semibold text-amber-500 tabular-nums">
              {metrics.pendingClaims}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Requires manager finalization
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">
              Total Claimed Value
            </CardTitle>
            <DollarSign className="h-4 w-4 text-primary" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <p className="font-mono text-2xl font-semibold tabular-nums">
              {formatCurrency(metrics.totalClaimedAmount)}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Gross submitted exposure
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">
              Net Payable Exposure
            </CardTitle>
            <CheckCircle2
              className="h-4 w-4 text-emerald-500"
              aria-hidden="true"
            />
          </CardHeader>
          <CardContent>
            <p className="font-mono text-2xl font-semibold text-emerald-500 tabular-nums">
              {formatCurrency(metrics.totalNetPayable)}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              After deductibles & caps
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Claims by Fraud Risk Level</CardTitle>
            <CardDescription className="text-xs">
              Distribution across LOW, MEDIUM, HIGH, and CRITICAL tiers.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={riskChartData}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="currentColor"
                  className="opacity-10"
                />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: "var(--muted-foreground)" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "var(--muted-foreground)" }} />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                  {riskChartData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={RISK_COLORS[entry.name] ?? "#00B7FF"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Adjudication Outcomes</CardTitle>
            <CardDescription className="text-xs">
              Final decisions vs. pending human review.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={decisionChartData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={3}
                >
                  {decisionChartData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={DECISION_COLORS[entry.name] ?? "#64748b"}
                    />
                  ))}
                </Pie>
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Pending HITL Queue */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">
            Pending Human-in-the-Loop Queue ({pendingQueue.length})
          </CardTitle>
          <CardDescription className="text-xs">
            Claims paused at the LangGraph HITL gate awaiting adjuster approval.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {pendingQueue.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="HITL queue is clear"
                description="All submitted claims have been finalized."
              />
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Policy</TableHead>
                  <TableHead>Damage</TableHead>
                  <TableHead className="text-right">Claimed</TableHead>
                  <TableHead className="text-right">Fraud Score</TableHead>
                  <TableHead>Risk</TableHead>
                  <TableHead>Agent Rec.</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pendingQueue.map((item) => (
                  <TableRow key={item.claimId}>
                    <TableCell className="font-mono text-xs font-medium">
                      {item.policyNumber}
                    </TableCell>
                    <TableCell className="text-xs">
                      {formatDamageType(item.damageType)}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">
                      {formatCurrency(item.claimedAmount)}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">
                      {item.fraudScore !== null ? `${item.fraudScore}/100` : "—"}
                    </TableCell>
                    <TableCell>
                      {item.riskLevel ? (
                        <StatusBadge status={item.riskLevel} />
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell>
                      {item.agentRecommendation ? (
                        <StatusBadge status={item.agentRecommendation} />
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={APP_ROUTES.MANAGER_CLAIM_DETAIL(item.sessionId)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        <span>Adjudicate</span>
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
