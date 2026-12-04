export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export const DEFAULT_REQUEST_TIMEOUT_MS = 30_000;

