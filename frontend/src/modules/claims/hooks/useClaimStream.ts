"use client";

import * as React from "react";
import { API_BASE_URL, getAccessToken, USE_MOCKS } from "@/shared/api-client";
import { ANALYTICS_EVENTS } from "@/shared/constants/analytics";
import { track } from "@/shared/services/analytics";
import type {
  ClaimSseEventType,
  ClaimStreamEvent,
  ExecutionTraceStep,
} from "../types/claims.types";

interface UseClaimStreamOptions {
  sessionId: string;
  enabled: boolean;
  initialTrace?: ExecutionTraceStep[];
}

interface UseClaimStreamResult {
  events: ClaimStreamEvent[];
  connectionState: "idle" | "connecting" | "live" | "completed" | "error";
  errorMessage: string | null;
}

const SSE_EVENT_TYPES: ClaimSseEventType[] = [
  "step_started",
  "tool_completed",
  "agent_thought",
  "awaiting_approval",
  "error",
];

function parseEventData(
  eventType: ClaimSseEventType,
  rawData: string,
): ClaimStreamEvent {
  try {
    const parsed = JSON.parse(rawData) as Record<string, unknown>;
    return {
      id: `${eventType}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      event: eventType,
      node: typeof parsed.node === "string" ? parsed.node : "pipeline",
      message:
        typeof parsed.message === "string"
          ? parsed.message
          : typeof parsed.summary === "string"
            ? parsed.summary
            : typeof parsed.error === "string"
              ? parsed.error
              : `Event ${eventType}`,
      timestamp:
        typeof parsed.timestamp === "string"
          ? parsed.timestamp
          : new Date().toISOString(),
      latencyMs:
        typeof parsed.latency_ms === "number" ? parsed.latency_ms : undefined,
      metadata: parsed,
    };
  } catch {
    return {
      id: `${eventType}-${Date.now()}`,
      event: eventType,
      node: "pipeline",
      message: rawData,
      timestamp: new Date().toISOString(),
    };
  }
}

export function useClaimStream({
  sessionId,
  enabled,
  initialTrace = [],
}: UseClaimStreamOptions): UseClaimStreamResult {
  const [events, setEvents] = React.useState<ClaimStreamEvent[]>([]);
  const [connectionState, setConnectionState] =
    React.useState<UseClaimStreamResult["connectionState"]>("idle");
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!enabled || !sessionId) return;

    if (USE_MOCKS) {
      let cancelled = false;
      queueMicrotask(() => {
        if (cancelled) return;
        setConnectionState("live");
        setErrorMessage(null);
        track(ANALYTICS_EVENTS.CLAIM_STREAM_CONNECTED, {
          session_id: sessionId,
          mode: "mock",
        });

        const baseEvents: ClaimStreamEvent[] = initialTrace.map((step, idx) => ({
          id: `mock-${step.step}-${idx}`,
          event:
            step.status === "awaiting_approval"
              ? "awaiting_approval"
              : "tool_completed",
          node: step.node,
          message: step.summary,
          timestamp: new Date(
            Date.now() - (initialTrace.length - idx) * 900,
          ).toISOString(),
          latencyMs: step.latencyMs,
        }));

        setEvents(baseEvents);
        setConnectionState("completed");
      });
      return () => {
        cancelled = true;
      };
    }

    const token = getAccessToken();
    if (!token) {
      queueMicrotask(() => {
        setConnectionState("error");
        setErrorMessage("Missing authentication token for live stream.");
      });
      return;
    }

    const streamUrl = `${API_BASE_URL}/api/claims/${encodeURIComponent(
      sessionId,
    )}/stream?token=${encodeURIComponent(token)}`;
    const eventSource = new EventSource(streamUrl);

    eventSource.onopen = () => {
      setConnectionState("live");
      track(ANALYTICS_EVENTS.CLAIM_STREAM_CONNECTED, {
        session_id: sessionId,
        mode: "sse",
      });
    };

    const listeners: Array<{
      type: ClaimSseEventType;
      handler: (e: MessageEvent<string>) => void;
    }> = [];

    for (const eventType of SSE_EVENT_TYPES) {
      const handler = (e: MessageEvent<string>): void => {
        const parsed = parseEventData(eventType, e.data);
        setEvents((prev) => [...prev, parsed]);
        track(ANALYTICS_EVENTS.CLAIM_STREAM_EVENT, {
          event_type: eventType,
          node: parsed.node,
        });
        if (eventType === "awaiting_approval") {
          setConnectionState("completed");
          eventSource.close();
        } else if (eventType === "error") {
          setConnectionState("error");
          setErrorMessage(parsed.message);
          eventSource.close();
        }
      };
      eventSource.addEventListener(eventType, handler as EventListener);
      listeners.push({ type: eventType, handler });
    }

    eventSource.onerror = () => {
      track(ANALYTICS_EVENTS.CLAIM_STREAM_ERROR, { session_id: sessionId });
      setConnectionState((prev) => (prev === "completed" ? prev : "error"));
      setErrorMessage((prev) => prev ?? "SSE stream connection closed.");
      eventSource.close();
    };

    return () => {
      for (const { type, handler } of listeners) {
        eventSource.removeEventListener(type, handler as EventListener);
      }
      eventSource.close();
    };
  }, [sessionId, enabled, initialTrace]);

  return { events, connectionState, errorMessage };
}

