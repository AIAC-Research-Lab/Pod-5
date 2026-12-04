"use client";

import * as React from "react";
import { CheckCircle2, DollarSign, XCircle } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatCurrency } from "@/shared/utils/format";
import type { LineItem, RulesResult } from "../types/claims.types";

interface PayoutLedgerCardProps {
  rulesResult: RulesResult | null;
  lineItems: LineItem[];
}

export function PayoutLedgerCard({
  rulesResult,
  lineItems,
}: PayoutLedgerCardProps): React.ReactElement {
  const payout = rulesResult?.payoutBreakdown;

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <DollarSign className="h-4 w-4 text-primary" aria-hidden="true" />
          Payout Breakdown & Rules
        </CardTitle>
        <CardDescription className="text-xs">
          Policy deductible, coverage cap, and deterministic rule checks.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-4">
        {payout && (
          <div className="grid grid-cols-2 gap-3 rounded-lg border border-border bg-muted/30 p-3 sm:grid-cols-4">
            <div>
              <p className="text-[11px] text-muted-foreground">Claimed</p>
              <p className="font-mono text-sm font-semibold text-foreground tabular-nums">
                {formatCurrency(payout.claimedAmount)}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-muted-foreground">Deductible</p>
              <p className="font-mono text-sm font-semibold text-foreground tabular-nums">
                -{formatCurrency(payout.deductible)}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-muted-foreground">Policy Limit</p>
              <p className="font-mono text-sm font-semibold text-foreground tabular-nums">
                {formatCurrency(payout.coverageLimit)}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-muted-foreground">Net Payable</p>
              <p className="font-mono text-sm font-semibold text-emerald-500 tabular-nums">
                {formatCurrency(payout.netPayableEstimate)}
              </p>
            </div>
          </div>
        )}

        {lineItems.length > 0 && (
          <div className="space-y-1.5">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Extracted Invoice Line Items
            </h4>
            <ul className="divide-y divide-border rounded-md border border-border">
              {lineItems.map((item, idx) => (
                <li
                  key={`${item.description}-${idx}`}
                  className="flex items-center justify-between px-3 py-2 text-xs"
                >
                  <span className="text-foreground">{item.description}</span>
                  <span className="font-mono font-medium text-foreground tabular-nums">
                    {formatCurrency(item.amount)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {rulesResult && (
          <div className="space-y-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Policy Rule Checks
            </h4>
            <ul className="space-y-1.5">
              {rulesResult.failedRules.map((rule) => (
                <li
                  key={rule.code}
                  className="flex items-start gap-2 rounded-md border border-rose-500/30 bg-rose-500/5 p-2.5 text-xs"
                >
                  <XCircle
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-semibold text-foreground">{rule.title}</p>
                    <p className="text-muted-foreground">{rule.message}</p>
                  </div>
                </li>
              ))}
              {rulesResult.passedRules.map((rule) => (
                <li
                  key={rule.code}
                  className="flex items-start gap-2 rounded-md border border-emerald-500/20 bg-emerald-500/5 p-2.5 text-xs"
                >
                  <CheckCircle2
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-semibold text-foreground">{rule.title}</p>
                    <p className="text-muted-foreground">{rule.message}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

