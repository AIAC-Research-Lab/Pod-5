"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowUpRight, FilePlus2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/modules/auth";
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

export function MyClaimsPage(): React.ReactElement {
  const { user } = useAuth();
  const [claims, setClaims] = React.useState<ClaimHistoryRecord[]>([]);
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  React.useEffect(() => {
    if (!user) return;
    const controller = new AbortController();

    async function loadMyClaims(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const data = await claimsService.getMyClaims(user!, controller.signal);
        if (!controller.signal.aborted) setClaims(data);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load claims.");
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }

    void loadMyClaims();
    return () => controller.abort();
  }, [user, reloadTick]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            My Claims
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Track submitted claims, payout estimates, and adjudication status.
          </p>
        </div>
        <Link href={APP_ROUTES.CUSTOMER_NEW_CLAIM}>
          <Button className="gap-1.5">
            <FilePlus2 className="h-4 w-4" aria-hidden="true" />
            <span>Submit Claim</span>
          </Button>
        </Link>
      </div>

      {isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : error ? (
        <ErrorState
          message={error}
          onRetry={() => setReloadTick((t) => t + 1)}
        />
      ) : claims.length === 0 ? (
        <EmptyState
          title="No claims submitted yet"
          description="Upload your first claim document or damage photo to begin."
          action={
            <Link href={APP_ROUTES.CUSTOMER_NEW_CLAIM}>
              <Button size="sm">Submit Claim</Button>
            </Link>
          }
        />
      ) : (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">
              Submitted Claims ({claims.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Policy</TableHead>
                  <TableHead>Incident Date</TableHead>
                  <TableHead>Damage</TableHead>
                  <TableHead className="text-right">Claimed</TableHead>
                  <TableHead className="text-right">Net Payable</TableHead>
                  <TableHead>Decision</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {claims.map((claim) => (
                  <TableRow key={claim.claimId}>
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
                      {claim.netPayable !== null
                        ? formatCurrency(claim.netPayable)
                        : "—"}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={claim.finalDecision} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={APP_ROUTES.CLAIM_DETAIL(claim.sessionId)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        <span>View</span>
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
