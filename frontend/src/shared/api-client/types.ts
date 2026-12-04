export type HttpMethod = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export type ServerErrorCode =
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "CONFLICT"
  | "VALIDATION_ERROR"
  | "CONTRACT_DRIFT"
  | "NETWORK_ERROR"
  | "TIMEOUT"
  | "ABORTED"
  | "SERVER_ERROR"
  | "UNKNOWN";

export interface RequestOptions {
  signal?: AbortSignal;
  headers?: Record<string, string>;
  timeoutMs?: number;
  replaySafe?: boolean;
  retries?: number;
}

