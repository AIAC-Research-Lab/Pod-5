"use client";

import * as React from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/shared/components/StatusBadge";
import type { FraudResult } from "../types/claims.types";

interface FraudRiskPanelProps {
  fraudResult: FraudResult | null;
}

export function FraudRiskPanel({
  fraudResult,
}: FraudRiskPanelProps): React.ReactElement {
  if (!fraudResult) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Fraud Risk Assessment</CardTitle>
          <CardDescription className="text-xs">
            Fraud scoring has not completed for this session.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const score = Math.max(0, Math.min(100, fraudResult.fraudScore));

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              {score >= 50 ? (
                <ShieldAlert
                  className="h-4 w-4 text-rose-500"
                  aria-hidden="true"
                />
              ) : (
                <ShieldCheck
                  className="h-4 w-4 text-emerald-500"
                  aria-hidden="true"
                />
              )}
              Fraud Risk Assessment
            </CardTitle>
            <CardDescription className="text-xs">
              Deterministic anomaly & visual corroboration score
            </CardDescription>
          </div>
          <StatusBadge status={fraudResult.riskLevel} />
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="space-y-2 rounded-lg border border-border bg-muted/30 p-3">
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-medium text-muted-foreground">
              Composite Fraud Score
            </span>
            <span className="font-mono text-2xl font-semibold text-foreground tabular-nums">
              {score}
              <span className="text-xs font-normal text-muted-foreground">
                /100
              </span>
            </span>
          </div>
          <Progress
            value={score}
            aria-label={`Fraud score ${score} out of 100`}
            className="h-2"
          />
        </div>

        <div className="space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Triggered Signals ({fraudResult.triggeredFlags.length})
          </h4>
          {fraudResult.triggeredFlags.length === 0 ? (
            <p className="rounded-md border border-dashed border-border p-3 text-xs text-muted-foreground">
              No fraud flags triggered.
            </p>
          ) : (
            <ul className="space-y-2">
              {fraudResult.triggeredFlags.map((flag) => (
                <li
                  key={flag.code}
                  className="rounded-md border border-border/80 bg-card p-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-foreground">
                      {flag.title}
                    </span>
                    <Badge
                      variant="outline"
                      className="font-mono text-[10px] tabular-nums"
                    >
                      +{flag.points} pts
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {flag.message}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

