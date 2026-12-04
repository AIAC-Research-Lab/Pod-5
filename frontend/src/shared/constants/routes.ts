export const APP_ROUTES = {
  HOME: "/",
  LOGIN: "/login",
  CUSTOMER_PORTAL: "/customer",
  CUSTOMER_NEW_CLAIM: "/customer/claims/new",
  MANAGER_PORTAL: "/manager",
  MANAGER_CLAIM_DETAIL: (sessionId: string) =>
    `/manager/claims/${encodeURIComponent(sessionId)}`,
  DASHBOARD: "/dashboard",
  CLAIM_SUBMIT: "/claims/submit",
  MY_CLAIMS: "/claims/my-claims",
  CLAIM_HISTORY: "/claims/history",
  CLAIM_DETAIL: (sessionId: string) => `/claims/${encodeURIComponent(sessionId)}`,
} as const;

const ALLOWED_INTERNAL_PREFIXES = [
  "/customer",
  "/manager",
  "/dashboard",
  "/claims/submit",
  "/claims/my-claims",
  "/claims/history",
  "/claims/",
] as const;

/**
 * Validate internal redirect targets to prevent open-redirect vulnerabilities.
 */
export function sanitizeRedirectPath(
  candidate: string | null | undefined,
  fallback: string,
): string {
  if (!candidate) return fallback;
  const trimmed = candidate.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//")) {
    return fallback;
  }
  const matches = ALLOWED_INTERNAL_PREFIXES.some(
    (prefix) => trimmed === prefix || trimmed.startsWith(prefix),
  );
  return matches ? trimmed : fallback;
}
