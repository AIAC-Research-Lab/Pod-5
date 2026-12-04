"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Eye, FileCheck2, Shield } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/modules/auth";
import { ErrorState } from "@/shared/components/ErrorState";
import { StatusBadge } from "@/shared/components/StatusBadge";
import { APP_ROUTES } from "@/shared/constants/routes";
import {
  formatCurrency,
  formatDamageType,
  formatDate,
} from "@/shared/utils/format";
import { ClaimProcessingTimeline } from "../../components/ClaimProcessingTimeline";
import { FraudRiskPanel } from "../../components/FraudRiskPanel";
import { HitlDecisionWorkbench } from "../../components/HitlDecisionWorkbench";
import { PayoutLedgerCard } from "../../components/PayoutLedgerCard";
import { useClaimStream } from "../../hooks/useClaimStream";
import { claimsService } from "../../services/claims.service";
import type { ClaimAnalysis } from "../../types/claims.types";

interface ClaimDetailPageProps {
  sessionId: string;
}

export function ClaimDetailPage({
  sessionId,
}: ClaimDetailPageProps): React.ReactElement {
  const { user } = useAuth();
  const [claim, setClaim] = React.useState<ClaimAnalysis | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  const isManager = user?.role === "MANAGER";

  React.useEffect(() => {
    if (!user || !sessionId) return;
    const controller = new AbortController();

    async function loadClaim(): Promise<void> {
      setIsLoading(true);
      setError(null);
      try {
        const data = await claimsService.getSession(
          sessionId,
          user!,
          controller.signal,
        );
        if (!controller.signal.aborted) {
          setClaim(data);
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load claim session.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }

    void loadClaim();
    return () => controller.abort();
  }, [sessionId, user, reloadTick]);

  const stream = useClaimStream({
    sessionId,
    enabled: Boolean(isManager && claim),
    initialTrace: claim?.executionTrace ?? [],
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-44 w-full" />
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-64 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    );
  }

  if (error || !claim) {
    return (
      <ErrorState
        message={error ?? "Claim session could not be loaded."}
        onRetry={() => setReloadTick((t) => t + 1)}
      />
    );
  }

  const backHref = isManager
    ? APP_ROUTES.MANAGER_PORTAL
    : APP_ROUTES.CUSTOMER_PORTAL;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link href={backHref}>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="-ml-2 mb-1 h-7 gap-1.5 text-xs text-muted-foreground"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isManager ? "Back to Dashboard" : "Back to My Claims"}</span>
            </Button>
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">
              Claim Session
            </h1>
            <Badge variant="outline" className="font-mono text-xs">
              {claim.sessionId}
            </Badge>
            <StatusBadge status={claim.status} />
            <StatusBadge status={claim.agentRecommendation} />
          </div>
        </div>
      </div>

      {/* Agent Reasoning Banner */}
      <Card className="border-border/80 bg-card/90">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-semibold">
            Adjudication Synthesis & Reasoning
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
            {claim.reasoning || "Awaiting synthesis output."}
          </p>
        </CardContent>
      </Card>

      {/* Live Pipeline Timeline */}
      <ClaimProcessingTimeline
        executionTrace={claim.executionTrace}
        streamEvents={stream.events}
        connectionState={stream.connectionState}
        isManager={Boolean(isManager)}
      />

      {/* Extracted Claim + Policy Details */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <FileCheck2
                  className="h-4 w-4 text-primary"
                  aria-hidden="true"
                />
                Extracted Claim Fields
              </CardTitle>
              <Badge variant="outline" className="font-mono text-xs tabular-nums">
                OCR {Math.round(claim.extractedClaim.extractionConfidence * 100)}%
              </Badge>
            </div>
            <CardDescription className="text-xs">
              Structured entities parsed from uploaded claim documents.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-muted-foreground">Policy Number</dt>
                <dd className="mt-0.5 font-mono font-semibold text-foreground">
                  {claim.extractedClaim.policyNumber ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Claimant</dt>
                <dd className="mt-0.5 font-medium text-foreground">
                  {claim.extractedClaim.claimantName ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Incident Date</dt>
                <dd className="mt-0.5 font-mono text-foreground">
                  {formatDate(claim.extractedClaim.incidentDate)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Filing Date</dt>
                <dd className="mt-0.5 font-mono text-foreground">
                  {formatDate(claim.extractedClaim.filingDate)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Damage Type</dt>
                <dd className="mt-0.5 font-medium text-foreground">
                  {formatDamageType(claim.extractedClaim.damageType)}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">Claimed Amount</dt>
                <dd className="mt-0.5 font-mono font-semibold text-foreground tabular-nums">
                  {formatCurrency(claim.extractedClaim.claimedAmount)}
                </dd>
              </div>
            </dl>

            {claim.extractedClaim.visualAssessment && (
              <div className="rounded-md border border-border bg-muted/30 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                    <Eye className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                    Visual Inspection
                  </span>
                  <Badge
                    variant="outline"
                    className={
                      claim.extractedClaim.visualAssessment.matchesClaimedType
                        ? "border-emerald-500/30 text-emerald-500"
                        : "border-rose-500/30 text-rose-500"
                    }
                  >
                    {claim.extractedClaim.visualAssessment.matchesClaimedType
                      ? "Corroborated"
                      : "Mismatch Flagged"}
                  </Badge>
                </div>
                <p className="mt-1.5 text-xs text-muted-foreground">
                  {claim.extractedClaim.visualAssessment.notes}
                </p>
              </div>
            )}

            {claim.extractedClaim.extractionWarnings.length > 0 && (
              <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3">
                <p className="text-xs font-semibold text-amber-500">
                  Extraction Warnings
                </p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-muted-foreground">
                  {claim.extractedClaim.extractionWarnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <Shield className="h-4 w-4 text-primary" aria-hidden="true" />
                Verified Policy Terms
              </CardTitle>
              {claim.policyDetails?.status && (
                <StatusBadge status={claim.policyDetails.status} />
              )}
            </div>
            <CardDescription className="text-xs">
              Authoritative policy record from database lookup.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!claim.policyDetails ? (
              <p className="text-xs text-muted-foreground">
                No matching policy record found.
              </p>
            ) : (
              <div className="space-y-4">
                <dl className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt className="text-muted-foreground">Policy Type</dt>
                    <dd className="mt-0.5 font-medium text-foreground">
                      {claim.policyDetails.policyType ?? "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">Policyholder</dt>
                    <dd className="mt-0.5 font-medium text-foreground">
                      {claim.policyDetails.holderName ?? "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">Effective Window</dt>
                    <dd className="mt-0.5 font-mono text-foreground">
                      {formatDate(claim.policyDetails.startDate)} →{" "}
                      {formatDate(claim.policyDetails.endDate)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">Waiting Period</dt>
                    <dd className="mt-0.5 font-mono text-foreground">
                      {claim.policyDetails.waitingPeriodDays ?? 0} days
                    </dd>
                  </div>
                </dl>

                <div className="space-y-2 text-xs">
                  <div>
                    <span className="text-muted-foreground">
                      Covered Damages:{" "}
                    </span>
                    <span className="font-mono text-foreground">
                      {claim.policyDetails.coveredDamages.join(", ") || "—"}
                    </span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Exclusions: </span>
                    <span className="font-mono text-rose-500">
                      {claim.policyDetails.exclusions.join(", ") || "None"}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Payout & Fraud Panels */}
      <div className="grid gap-6 lg:grid-cols-2">
        <PayoutLedgerCard
          rulesResult={claim.rulesResult}
          lineItems={claim.extractedClaim.lineItems}
        />
        <FraudRiskPanel fraudResult={claim.fraudResult} />
      </div>

      {/* Manager-Only HITL Workbench */}
      {isManager && (
        <HitlDecisionWorkbench claim={claim} onUpdated={setClaim} />
      )}
    </div>
  );
}
