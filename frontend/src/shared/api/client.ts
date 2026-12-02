// The ONLY module allowed to call fetch(). See frontend/skill.md → API integration rules.

const defaultApiBaseUrl = import.meta.env.DEV ? window.location.origin : "http://localhost:8080";
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? defaultApiBaseUrl).replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly correlationId: string | null;
  readonly details: unknown;

  constructor(status: number, code: string, message: string, correlationId: string | null, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
    this.details = details;
  }
}

interface TokenProvider {
  getAccessToken: () => string | null;
  /** Attempt a refresh; resolve true if a new access token is available. */
  refresh: () => Promise<boolean>;
}

let tokens: TokenProvider = { getAccessToken: () => null, refresh: async () => false };

export function configureTokens(provider: TokenProvider): void {
  tokens = provider;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined | null>;
  headers?: Record<string, string>;
  auth?: boolean;
}

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(`${API_BASE_URL}${path}`);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  return url.toString();
}

export async function parseError(response: Response): Promise<ApiError> {
  const correlationId = response.headers.get("X-Correlation-ID");
  try {
    const data = (await response.json()) as { error?: { code?: string; message?: string; details?: unknown } };
    if (data.error?.code) {
      return new ApiError(response.status, data.error.code, data.error.message ?? "Request failed", correlationId, data.error.details);
    }
  } catch {
    // non-JSON body
  }
  return new ApiError(response.status, "HTTP_ERROR", `Request failed (${response.status})`, correlationId);
}

export async function api<T>(path: string, options: RequestOptions = {}, retried = false): Promise<T> {
  const { method = "GET", body, query, headers = {}, auth = true } = options;
  const finalHeaders: Record<string, string> = {
    Accept: "application/json",
    "X-Correlation-ID": crypto.randomUUID(),
    ...headers,
  };
  if (body !== undefined) finalHeaders["Content-Type"] = "application/json";
  const token = auth ? tokens.getAccessToken() : null;
  if (token) finalHeaders.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers: finalHeaders,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach SurakshaHub. Check your connection.", null);
  }

  if (response.status === 401 && token && !retried && (await tokens.refresh())) {
    return api<T>(path, options, true);
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
