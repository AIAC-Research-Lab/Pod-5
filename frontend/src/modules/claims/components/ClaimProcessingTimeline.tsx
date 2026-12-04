"use client";

import * as React from "react";
import {
  Activity,
  CheckCircle2,
  Clock,
  Cpu,
  PauseCircle,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatDateTime, formatLatency } from "@/shared/utils/format";
import type {
  ClaimStreamEvent,
  ExecutionTraceStep,
} from "../types/claims.types";

const PIPELINE_NODES = [
  { id: "ingest_node", label: "1. Document Ingestion" },
  { id: "verify_policy_node", label: "2. Policy & Duplicate Check" },
  { id: "adjudicate_node", label: "3. Rules & Fraud Scoring" },
  { id: "synthesize_node", label: "4. Synthesis & HITL Gate" },
  { id: "finalize_node", label: "5. Finalize & Notify" },
] as const;

interface ClaimProcessingTimelineProps {
  executionTrace: ExecutionTraceStep[];
  streamEvents: ClaimStreamEvent[];
  connectionState: "idle" | "connecting" | "live" | "completed" | "error";
  isManager: boolean;
}

export function ClaimProcessingTimeline({
  executionTrace,
  streamEvents,
  connectionState,
  isManager,
}: ClaimProcessingTimelineProps): React.ReactElement {
  const traceByNode = React.useMemo(() => {
    const map = new Map<string, ExecutionTraceStep>();
    for (const step of executionTrace) {
      map.set(step.node, step);
    }
    return map;
  }, [executionTrace]);

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Cpu className="h-4 w-4 text-primary" aria-hidden="true" />
              LangGraph Adjudication Pipeline
            </CardTitle>
            <CardDescription className="text-xs">
              Deterministic execution trace and live node telemetry.
            </CardDescription>
          </div>
          {isManager && (
            <Badge
              variant="outline"
              className="gap-1.5 font-mono text-[11px] uppercase"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  connectionState === "live"
                    ? "animate-pulse bg-emerald-500"
                    : connectionState === "error"
                      ? "bg-rose-500"
                      : "bg-sky-500"
                }`}
              />
              <span>SSE: {connectionState}</span>
            </Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        <div className="grid gap-2.5 sm:grid-cols-5">
          {PIPELINE_NODES.map((node) => {
            const step = traceByNode.get(node.id);
            const status = step?.status ?? "pending";
            const isDone = status === "completed";
            const isPaused = status === "awaiting_approval";
            const isError = status === "error";

            return (
              <div
                key={node.id}
                className={`rounded-lg border p-3 transition-colors ${
                  isDone
                    ? "border-emerald-500/30 bg-emerald-500/5"
                    : isPaused
                      ? "border-amber-500/40 bg-amber-500/10"
                      : isError
                        ? "border-rose-500/40 bg-rose-500/10"
                        : "border-border/60 bg-muted/20 opacity-70"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  {isDone ? (
                    <CheckCircle2
                      className="h-4 w-4 text-emerald-500"
                      aria-hidden="true"
                    />
                  ) : isPaused ? (
                    <PauseCircle
                      className="h-4 w-4 text-amber-500"
                      aria-hidden="true"
                    />
                  ) : isError ? (
                    <XCircle
                      className="h-4 w-4 text-rose-500"
                      aria-hidden="true"
                    />
                  ) : (
                    <Clock
                      className="h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                  )}
                  <span className="font-mono text-[10px] text-muted-foreground tabular-nums">
                    {step ? formatLatency(step.latencyMs) : "—"}
                  </span>
                </div>
                <p className="mt-2 text-xs font-semibold text-foreground">
                  {node.label}
                </p>
                <p className="mt-1 line-clamp-2 text-[11px] leading-snug text-muted-foreground">
                  {step?.summary ?? "Waiting for execution"}
                </p>
              </div>
            );
          })}
        </div>

        {isManager && streamEvents.length > 0 && (
          <div className="rounded-lg border border-border bg-muted/30 p-3">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
              <Activity className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Live Event Stream</span>
            </div>
            <ol className="space-y-1.5">
              {streamEvents.map((ev) => (
                <li
                  key={ev.id}
                  className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border/40 pb-1.5 text-xs last:border-0 last:pb-0"
                >
                  <div className="flex items-center gap-2">
                    <Badge
                      variant="outline"
                      className="font-mono text-[10px] uppercase"
                    >
                      {ev.event}
                    </Badge>
                    <span className="font-mono text-[11px] text-primary">
                      {ev.node}
                    </span>
                    <span className="text-muted-foreground">{ev.message}</span>
                  </div>
                  <span className="font-mono text-[10px] text-muted-foreground tabular-nums">
                    {formatDateTime(ev.timestamp)}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

