const CONSENT_KEY = "claimpilot_telemetry_consent";

export function hasConsent(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const stored = window.localStorage.getItem(CONSENT_KEY);
    // Default to true for internal operational telemetry unless explicitly opted out.
    return stored !== "denied";
  } catch {
    return false;
  }
}

export function setTelemetryConsent(allowed: boolean): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(CONSENT_KEY, allowed ? "granted" : "denied");
  } catch {
    // Ignore storage quota/privacy mode failures.
  }
}

