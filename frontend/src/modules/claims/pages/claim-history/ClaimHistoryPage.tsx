"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowUpRight, Search } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { EmptyState } from "@/shared/components/EmptyState";
import { ErrorState } from "@/shared/components/ErrorState";
import { StatusBadge } from "@/shared/components/StatusBadge";
import { APP_ROUTES } from "@/shared/constants/routes";
import {
  formatCurrency,
  formatDamageType,
  formatDate,
} from "@/shared/utils/format";
import { claimsService } from "../../services/claims.service";
import type { ClaimHistoryRecord } from "../../types/claims.types";

export function ClaimHistoryPage(): React.ReactElement {
  const [claims, setClaims] = React.useState<ClaimHistoryRecord[]>([]);
  const [search, setSearch] = React.useState("");
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  React.useEffect(() => {
    const controller = new AbortController();

    async function loadHistory(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const data = await claimsService.getHistory(50, controller.signal);
        if (!controller.signal.aborted) setClaims(data);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load claim history.",
        );
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }

    void loadHistory();
    return () => controller.abort();
  }, [reloadTick]);

  const filtered = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return claims;
    return claims.filter(
      (c) =>
        c.policyNumber.toLowerCase().includes(q) ||
        c.damageType.toLowerCase().includes(q) ||
        c.finalDecision.toLowerCase().includes(q) ||
        c.claimId.toLowerCase().includes(q),
    );
  }, [claims, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Claim History Ledger
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Complete audit ledger of adjudicated and pending insurance claims.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search
            className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            type="search"
            aria-label="Filter claims"
            placeholder="Search policy, damage, decision..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
      </div>

      {isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : error ? (
        <ErrorState
          message={error}
          onRetry={() => setReloadTick((t) => t + 1)}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No matching claims"
          description="Try clearing your search filter or submit a new claim."
        />
      ) : (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">
              Claims ({filtered.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Claim ID</TableHead>
                  <TableHead>Policy</TableHead>
                  <TableHead>Incident</TableHead>
                  <TableHead>Damage</TableHead>
                  <TableHead className="text-right">Claimed</TableHead>
                  <TableHead className="text-right">Fraud</TableHead>
                  <TableHead>Risk</TableHead>
                  <TableHead>Decision</TableHead>
                  <TableHead className="text-right">Workbench</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((claim) => (
                  <TableRow key={claim.claimId}>
                    <TableCell className="font-mono text-xs">
                      {claim.claimId}
                    </TableCell>
                    <TableCell className="font-mono text-xs font-medium">
                      {claim.policyNumber}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">
                      {formatDate(claim.incidentDate)}
                    </TableCell>
                    <TableCell className="text-xs">
                      {formatDamageType(claim.damageType)}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">
                      {formatCurrency(claim.claimedAmount)}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">
                      {claim.fraudScore !== null ? `${claim.fraudScore}/100` : "—"}
                    </TableCell>
                    <TableCell>
                      {claim.riskLevel ? (
                        <StatusBadge status={claim.riskLevel} />
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={claim.finalDecision} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={APP_ROUTES.MANAGER_CLAIM_DETAIL(claim.sessionId)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        <span>Review</span>
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
