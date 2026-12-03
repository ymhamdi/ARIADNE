import type { AccessPurpose, ActorRole, ErrorResponse } from "@/lib/types/contracts";

export class WaselCareApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly requestId?: string;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
    requestId?: string,
  ) {
    super(message);
    this.name = "WaselCareApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export interface ApiClientContext {
  accessToken?: string | null;
  activeRole?: ActorRole | null;
  organizationId?: string | null;
  purpose?: AccessPurpose | null;
}

const DEFAULT_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

async function performApiFetch(
  path: string,
  options: RequestInit = {},
  ctx: ApiClientContext = {},
): Promise<Response> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (ctx.accessToken) {
    headers.set("Authorization", `Bearer ${ctx.accessToken}`);
  }
  if (ctx.activeRole) {
    headers.set("X-Active-Role", ctx.activeRole);
  }
  if (ctx.organizationId) {
    headers.set("X-Organization-Id", ctx.organizationId);
  }
  if (ctx.purpose) {
    headers.set("X-Access-Purpose", ctx.purpose);
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${DEFAULT_BASE_URL}${normalizedPath}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let parsed: ErrorResponse | null = null;
    try {
      parsed = (await response.json()) as ErrorResponse;
    } catch {
      parsed = null;
    }
    if (parsed?.error) {
      throw new WaselCareApiError(
        response.status,
        parsed.error.code,
        parsed.error.message,
        parsed.error.details ?? {},
        parsed.error.request_id,
      );
    }
    throw new WaselCareApiError(
      response.status,
      "HTTP_ERROR",
      `Request failed with status ${response.status}`,
    );
  }

  return response;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  ctx: ApiClientContext = {},
): Promise<T> {
  const response = await performApiFetch(path, options, ctx);
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function apiBlobRequest(
  path: string,
  options: RequestInit = {},
  ctx: ApiClientContext = {},
): Promise<Blob> {
  const response = await performApiFetch(path, options, ctx);
  return response.blob();
}
