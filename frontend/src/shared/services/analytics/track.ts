import type { AnalyticsEvent } from "@/shared/constants/analytics";
import { analyticsAdapters, type AnalyticsProps } from "./adapters";
import { hasConsent } from "./consent";

const MAX_PROP_STRING_LENGTH = 120;

function sanitizeProps(props?: AnalyticsProps): AnalyticsProps | undefined {
  if (!props) return undefined;
  const clean: AnalyticsProps = {};
  for (const [key, value] of Object.entries(props)) {
    if (typeof value === "string") {
      clean[key] = value.slice(0, MAX_PROP_STRING_LENGTH);
    } else if (
      typeof value === "number" ||
      typeof value === "boolean" ||
      value === null
    ) {
      clean[key] = value;
    }
  }
  return clean;
}

export function track(event: AnalyticsEvent, props?: AnalyticsProps): void {
  if (!hasConsent()) return;
  const safeProps = sanitizeProps(props);
  for (const adapter of analyticsAdapters) {
    try {
      void Promise.resolve(adapter(event, safeProps)).catch(() => {
        // Best-effort dispatch: never propagate adapter failures.
      });
    } catch {
      // Ignore synchronous adapter errors.
    }
  }
}

