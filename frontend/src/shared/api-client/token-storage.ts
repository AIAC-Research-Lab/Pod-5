const TOKEN_STORAGE_KEY = "claimpilot_access_token";

let inMemoryToken: string | null = null;

function isTokenExpired(token: string): boolean {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return false;
    const payloadJson = atob(parts[1].replace(/-/g, "+").replace(/_/g, "/"));
    const payload = JSON.parse(payloadJson) as { exp?: number };
    if (typeof payload.exp !== "number") return false;
    return Date.now() >= payload.exp * 1000;
  } catch {
    return false;
  }
}

export function getAccessToken(): string | null {
  if (inMemoryToken) {
    if (isTokenExpired(inMemoryToken)) {
      clearAccessToken();
      return null;
    }
    return inMemoryToken;
  }
  if (typeof window === "undefined") return null;
  try {
    const stored = window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
    if (!stored) return null;
    if (isTokenExpired(stored)) {
      clearAccessToken();
      return null;
    }
    inMemoryToken = stored;
    return stored;
  } catch {
    return null;
  }
}

export function setAccessToken(token: string): void {
  inMemoryToken = token;
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // Fallback to in-memory only if sessionStorage is unavailable.
  }
}

export function clearAccessToken(): void {
  inMemoryToken = null;
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage cleanup errors.
  }
}

