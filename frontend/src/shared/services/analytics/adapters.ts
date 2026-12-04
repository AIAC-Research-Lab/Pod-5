import type { AnalyticsEvent } from "@/shared/constants/analytics";

export type AnalyticsProps = Record<string, string | number | boolean | null>;

export type AnalyticsAdapter = (
  event: AnalyticsEvent,
  props?: AnalyticsProps,
) => void | Promise<void>;

const devConsoleAdapter: AnalyticsAdapter = (event, props) => {
  if (typeof window === "undefined") return;
  if (process.env.NODE_ENV === "development") {
    console.debug(`[ClaimPilot:telemetry] ${event}`, props ?? {});
  }
};

export const analyticsAdapters: AnalyticsAdapter[] = [devConsoleAdapter];

