"use client";

import * as React from "react";
import { CheckCircle2, RefreshCw, SlidersHorizontal, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/shared/api-client";
import { claimsService } from "../services/claims.service";
import type { ClaimAnalysis, HumanDecision } from "../types/claims.types";

interface HitlDecisionWorkbenchProps {
  claim: ClaimAnalysis;
  onUpdated: (next: ClaimAnalysis) => void;
}

export function HitlDecisionWorkbench({
  claim,
  onUpdated,
}: HitlDecisionWorkbenchProps): React.ReactElement {
  const [claimedAmountInput, setClaimedAmountInput] = React.useState(
    String(claim.extractedClaim.claimedAmount ?? ""),
  );
  const [damageTypeInput, setDamageTypeInput] = React.useState(
    claim.extractedClaim.damageType ?? "",
  );
  const [adjusterFeedback, setAdjusterFeedback] = React.useState("");
  const [reviewerNotes, setReviewerNotes] = React.useState("");
  const [busyAction, setBusyAction] = React.useState<
    "re_evaluate" | "APPROVED" | "REJECTED" | null
  >(null);
  const [error, setError] = React.useState<string | null>(null);

  const isCompleted = claim.status === "COMPLETED";

  const handleReEvaluate = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setError(null);
    setBusyAction("re_evaluate");
    try {
      const overrides: Record<string, unknown> = {};
      const parsedAmount = Number(claimedAmountInput);
      if (!Number.isNaN(parsedAmount) && parsedAmount > 0) {
        overrides.claimed_amount = parsedAmount;
      }
      if (damageTypeInput.trim()) {
        overrides.damage_type = damageTypeInput.trim();
      }
      const updated = await claimsService.reEvaluate(claim.sessionId, {
        fieldOverrides: overrides,
        adjusterFeedback,
      });
      onUpdated(updated);
      setAdjusterFeedback("");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to re-evaluate claim.",
      );
    } finally {
      setBusyAction(null);
    }
  };

  const handleFinalize = async (decision: HumanDecision): Promise<void> => {
    setError(null);
    setBusyAction(decision);
    try {
      const updated = await claimsService.finalize(claim.sessionId, {
        humanDecision: decision,
        reviewerNotes,
      });
      onUpdated(updated);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to finalize claim.",
      );
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <Card className="border-border bg-card">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <SlidersHorizontal className="h-4 w-4 text-primary" aria-hidden="true" />
          Human-in-the-Loop (HITL) Workbench
        </CardTitle>
        <CardDescription className="text-xs">
          {isCompleted
            ? "This claim session has been finalized and persisted."
            : "Override extracted fields to re-run adjudication, or commit a final decision."}
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-5">
        {error && (
          <div
            role="alert"
            className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleReEvaluate} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="override-amount" className="text-xs">
                Claimed Amount (USD)
              </Label>
              <Input
                id="override-amount"
                type="number"
                step="0.01"
                min="0"
                disabled={isCompleted || busyAction !== null}
                value={claimedAmountInput}
                onChange={(e) => setClaimedAmountInput(e.target.value)}
                className="font-mono text-xs"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="override-damage" className="text-xs">
                Damage Type
              </Label>
              <Input
                id="override-damage"
                type="text"
                disabled={isCompleted || busyAction !== null}
                value={damageTypeInput}
                onChange={(e) => setDamageTypeInput(e.target.value)}
                className="font-mono text-xs"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="adjuster-feedback" className="text-xs">
              Adjuster Feedback (for re-evaluation)
            </Label>
            <Textarea
              id="adjuster-feedback"
              rows={2}
              disabled={isCompleted || busyAction !== null}
              value={adjusterFeedback}
              onChange={(e) => setAdjusterFeedback(e.target.value)}
              placeholder="e.g., Verified supplementary repair invoice; adjust claimed amount."
              className="text-xs"
            />
          </div>

          <Button
            type="submit"
            variant="outline"
            size="sm"
            disabled={isCompleted || busyAction !== null}
            className="gap-1.5"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${
                busyAction === "re_evaluate" ? "animate-spin" : ""
              }`}
              aria-hidden="true"
            />
            <span>
              {busyAction === "re_evaluate"
                ? "Re-evaluating..."
                : "Override & Re-evaluate"}
            </span>
          </Button>
        </form>

        <Separator />

        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="reviewer-notes" className="text-xs">
              Final Reviewer Notes
            </Label>
            <Textarea
              id="reviewer-notes"
              rows={2}
              disabled={isCompleted || busyAction !== null}
              value={reviewerNotes}
              onChange={(e) => setReviewerNotes(e.target.value)}
              placeholder="Document rationale for audit log and customer notification..."
              className="text-xs"
            />
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Button
              type="button"
              disabled={isCompleted || busyAction !== null}
              onClick={() => void handleFinalize("APPROVED")}
              className="gap-1.5 bg-emerald-600 text-white hover:bg-emerald-700 dark:border-[#22C55E]/35 dark:bg-[#22C55E]/15 dark:text-[#22C55E] dark:hover:border-[#22C55E]/60 dark:hover:bg-[#22C55E]/25 dark:[&_svg]:text-[#22C55E]"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              <span>
                {busyAction === "APPROVED" ? "Approving..." : "Approve Claim"}
              </span>
            </Button>

            <Button
              type="button"
              variant="destructive"
              disabled={isCompleted || busyAction !== null}
              onClick={() => void handleFinalize("REJECTED")}
              className="gap-1.5"
            >
              <XCircle className="h-4 w-4" aria-hidden="true" />
              <span>
                {busyAction === "REJECTED" ? "Rejecting..." : "Reject Claim"}
              </span>
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

