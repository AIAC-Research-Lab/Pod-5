import { API_BASE_URL, DEFAULT_REQUEST_TIMEOUT_MS } from "./config";
import { ApiError, statusToErrorCode } from "./error";
import { getAccessToken } from "./token-storage";
import type { HttpMethod, RequestOptions } from "./types";

const sleep = (ms: number): Promise<void> =>
  new Promise((resolve) => setTimeout(resolve, ms));

function buildUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  let detailMessage = `Request failed with status ${response.status}`;
  let fields: Record<string, string[]> | undefined;

  try {
    const body = (await response.json()) as {
      detail?: string | Array<{ loc?: Array<string | number>; msg?: string }>;
      message?: string;
    };
    if (typeof body.detail === "string" && body.detail.trim()) {
      detailMessage = body.detail;
    } else if (Array.isArray(body.detail) && body.detail.length > 0) {
      detailMessage = body.detail
        .map((item) => item.msg ?? "Validation error")
        .join("; ");
      fields = {};
      for (const item of body.detail) {
        const key = String(item.loc?.[item.loc.length - 1] ?? "form");
        fields[key] = [...(fields[key] ?? []), item.msg ?? "Invalid value"];
      }
    } else if (typeof body.message === "string" && body.message.trim()) {
      detailMessage = body.message;
    }
  } catch {
    // Response body is not JSON; fall back to status message.
  }

  return new ApiError(
    detailMessage,
    response.status,
    statusToErrorCode(response.status),
    fields,
  );
}

async function executeOnce<T>(
  method: HttpMethod,
  path: string,
  body?: unknown,
  options: RequestOptions = {},
): Promise<T> {
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_REQUEST_TIMEOUT_MS;
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const externalSignal = options.signal;
  const onExternalAbort = (): void => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      clearTimeout(timeoutId);
      throw new ApiError("Request was cancelled.", 0, "ABORTED");
    }
    externalSignal.addEventListener("abort", onExternalAbort, { once: true });
  }

  const headers: Record<string, string> = {
    ...(options.headers ?? {}),
  };

  const token = getAccessToken();
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    if (!headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    requestBody = JSON.stringify(body);
  }

  try {
    const response = await fetch(buildUrl(path), {
      method,
      headers,
      body: requestBody,
      signal: controller.signal,
    });

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const text = await response.text();
    if (!text) {
      return undefined as T;
    }
    return JSON.parse(text) as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      const code = externalSignal?.aborted ? "ABORTED" : "TIMEOUT";
      const msg =
        code === "ABORTED"
          ? "Request was cancelled."
          : "Request timed out. Please try again.";
      throw new ApiError(msg, 0, code);
    }
    throw new ApiError(
      "Unable to reach ClaimPilot API. Check your connection.",
      0,
      "NETWORK_ERROR",
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

async function request<T>(
  method: HttpMethod,
  path: string,
  body?: unknown,
  options: RequestOptions = {},
): Promise<T> {
  const replaySafe = options.replaySafe ?? method === "GET";
  const maxRetries = replaySafe ? (options.retries ?? 2) : 0;

  let attempt = 0;
  let delay = 300;

  while (true) {
    try {
      return await executeOnce<T>(method, path, body, options);
    } catch (err) {
      if (!(err instanceof ApiError)) throw err;
      const isRetryable =
        replaySafe &&
        err.code !== "ABORTED" &&
        (err.code === "NETWORK_ERROR" || err.status >= 500);
      if (attempt >= maxRetries || !isRetryable) {
        throw err;
      }
      attempt += 1;
      await sleep(delay + Math.random() * 100);
      delay *= 2;
    }
  }
}

export const apiClient = {
  get<T>(path: string, options?: RequestOptions): Promise<T> {
    return request<T>("GET", path, undefined, options);
  },
  post<T>(path: string, body?: unknown, options?: RequestOptions): Promise<T> {
    return request<T>("POST", path, body, options);
  },
  patch<T>(path: string, body?: unknown, options?: RequestOptions): Promise<T> {
    return request<T>("PATCH", path, body, options);
  },
  put<T>(path: string, body?: unknown, options?: RequestOptions): Promise<T> {
    return request<T>("PUT", path, body, options);
  },
  delete<T>(path: string, options?: RequestOptions): Promise<T> {
    return request<T>("DELETE", path, undefined, options);
  },
} as const;

