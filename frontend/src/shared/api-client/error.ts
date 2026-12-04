import type { ServerErrorCode } from "./types";

export class ApiError extends Error {
  readonly code: ServerErrorCode;
  readonly status: number;
  readonly fields?: Record<string, string[]>;

  constructor(
    message: string,
    status: number,
    code: ServerErrorCode = "UNKNOWN",
    fields?: Record<string, string[]>,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

export function statusToErrorCode(status: number): ServerErrorCode {
  if (status === 401) return "UNAUTHORIZED";
  if (status === 403) return "FORBIDDEN";
  if (status === 404) return "NOT_FOUND";
  if (status === 409) return "CONFLICT";
  if (status === 422 || status === 400) return "VALIDATION_ERROR";
  if (status >= 500) return "SERVER_ERROR";
  return "UNKNOWN";
}

