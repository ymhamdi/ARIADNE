/**
 * The single Axios client of the app (docs/ARCHITECTURE.md §9).
 *
 * - baseURL "/api" (the Vite dev/preview server proxies it to http://localhost:8000);
 * - adds `Authorization: Bearer <jwt>` from the session storage;
 * - turns EVERY failure into an `ApiError {status, code, message, details}`: the backend error
 *   envelope `{error: {code, message, details}}` when present, otherwise a French fallback
 *   message (network down, timeout, proxy error page, …). Code that catches errors from this
 *   client (TanStack Query `error`, `mutateAsync` rejections) therefore always gets an ApiError;
 * - a 401 on a request that carried a token fires AUTH_UNAUTHORIZED_EVENT → AuthContext logs out.
 */
import axios, { AxiosError, type AxiosResponseHeaders, type RawAxiosResponseHeaders } from 'axios';

import { emitUnauthorized, getStoredToken } from '@/contexts/authStorage';
import i18n from '@/i18n';
import type { ValidationErrorDetail } from '@/types/api';

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Do not treat a 401 from this request as an expired session (e.g. password re-checks). */
    skipUnauthorizedEvent?: boolean;
  }
}

export const DEFAULT_TIMEOUT_MS = 30_000;
/** AI calls run a local LLM: give them more time than the backend's own Ollama timeout. */
export const AI_TIMEOUT_MS = 180_000;
export const UPLOAD_TIMEOUT_MS = 120_000;

export interface ApiErrorInit {
  status: number;
  code: string;
  message: string;
  details?: unknown;
  cause?: unknown;
}

/** Normalised API failure. `status` is 0 when no HTTP response was received. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(init: ApiErrorInit) {
    super(init.message, init.cause === undefined ? undefined : { cause: init.cause });
    this.name = 'ApiError';
    this.status = init.status;
    this.code = init.code;
    this.details = init.details ?? null;
  }

  /** No HTTP response (offline, DNS, CORS, timeout, cancelled). */
  get isNetworkError(): boolean {
    return this.status === 0;
  }

  /** `validation_error` details as `[{field, message}]`; empty for other errors. */
  get fieldErrors(): ValidationErrorDetail[] {
    return extractFieldErrors(this.details);
  }

  is(...codes: string[]): boolean {
    return codes.includes(this.code);
  }
}

export function isApiError(value: unknown): value is ApiError {
  return value instanceof ApiError;
}

/* ---------------------------------------------------------------------------------------------- */

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function translate(key: string): string {
  return i18n.t(key, { ns: 'common' });
}

/** "body.patient_profile.city" → "patient_profile.city" (field names as used in forms). */
export function normalizeFieldName(field: string): string {
  return field.replace(/^(body|query|path)\./, '');
}

function extractFieldErrors(details: unknown): ValidationErrorDetail[] {
  if (!Array.isArray(details)) return [];
  const result: ValidationErrorDetail[] = [];
  for (const item of details) {
    if (isRecord(item) && typeof item.field === 'string' && typeof item.message === 'string') {
      result.push({ field: normalizeFieldName(item.field), message: item.message });
    }
  }
  return result;
}

interface ParsedError {
  code: string;
  message: string;
  details?: unknown;
}

function parseEnvelope(body: unknown): ParsedError | null {
  if (!isRecord(body) || !isRecord(body.error)) return null;
  const { code, message, details } = body.error;
  if (typeof code !== 'string' || typeof message !== 'string' || !code || !message) return null;
  return { code, message, details };
}

/** Tolerates FastAPI's default `{detail: …}` shape in case a response escapes the envelope. */
function parseFastApiDetail(status: number, body: unknown): ParsedError | null {
  if (!isRecord(body)) return null;
  const { detail } = body;
  if (typeof detail === 'string' && detail) {
    return { code: statusFallback(status).code, message: detail };
  }
  if (Array.isArray(detail)) {
    const details: ValidationErrorDetail[] = detail.filter(isRecord).map((item) => {
      const loc = Array.isArray(item.loc) ? item.loc.map(String) : [];
      return {
        field: normalizeFieldName(loc.join('.')),
        message: typeof item.msg === 'string' ? item.msg : translate('errors.validation'),
      };
    });
    return { code: 'validation_error', message: translate('errors.validation'), details };
  }
  return null;
}

const STATUS_FALLBACKS: Record<number, { code: string; key: string }> = {
  400: { code: 'bad_request', key: 'errors.badRequest' },
  401: { code: 'unauthorized', key: 'errors.unauthorized' },
  403: { code: 'forbidden', key: 'errors.forbidden' },
  404: { code: 'not_found', key: 'errors.notFound' },
  409: { code: 'conflict', key: 'errors.conflict' },
  413: { code: 'file_too_large', key: 'errors.tooLarge' },
  415: { code: 'unsupported_file_type', key: 'errors.unsupportedType' },
  422: { code: 'validation_error', key: 'errors.validation' },
  429: { code: 'too_many_requests', key: 'errors.tooManyRequests' },
  502: { code: 'bad_gateway', key: 'errors.unavailable' },
  503: { code: 'service_unavailable', key: 'errors.unavailable' },
  504: { code: 'gateway_timeout', key: 'errors.timeout' },
};

function statusFallback(status: number): { code: string; key: string } {
  const known = STATUS_FALLBACKS[status];
  if (known) return known;
  if (status >= 500) return { code: 'server_error', key: 'errors.server' };
  return { code: `http_${status}`, key: 'errors.generic' };
}

function fromAxiosError(error: AxiosError, body: unknown): ApiError {
  const { response } = error;
  if (!response) {
    if (error.code === AxiosError.ERR_CANCELED || axios.isCancel(error)) {
      return new ApiError({
        status: 0,
        code: 'request_cancelled',
        message: translate('errors.cancelled'),
        cause: error,
      });
    }
    if (error.code === AxiosError.ECONNABORTED || error.code === AxiosError.ETIMEDOUT) {
      return new ApiError({
        status: 0,
        code: 'timeout',
        message: translate('errors.timeout'),
        cause: error,
      });
    }
    return new ApiError({
      status: 0,
      code: 'network_error',
      message: translate('errors.network'),
      cause: error,
    });
  }
  const { status } = response;
  const parsed = parseEnvelope(body) ?? parseFastApiDetail(status, body);
  if (parsed) return new ApiError({ status, ...parsed, cause: error });
  const fallback = statusFallback(status);
  return new ApiError({
    status,
    code: fallback.code,
    message: translate(fallback.key),
    cause: error,
  });
}

/**
 * Synchronous normalisation of any thrown value. Safe to call on values that already are
 * ApiErrors (returned unchanged).
 */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (axios.isAxiosError(error)) return fromAxiosError(error, error.response?.data);
  return new ApiError({
    status: 0,
    code: 'unknown_error',
    message: translate('errors.generic'),
    cause: error,
  });
}

async function blobToText(blob: Blob): Promise<string> {
  if (typeof blob.text === 'function') return blob.text();
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : '');
    reader.onerror = () => reject(reader.error ?? new Error('FileReader failed'));
    reader.readAsText(blob);
  });
}

/** Error bodies of `responseType: 'blob'` requests arrive as Blobs: read them as JSON. */
async function readErrorBody(data: unknown): Promise<unknown> {
  try {
    if (typeof Blob !== 'undefined' && data instanceof Blob) {
      const text = await blobToText(data);
      return text ? (JSON.parse(text) as unknown) : null;
    }
    if (data instanceof ArrayBuffer) {
      return JSON.parse(new TextDecoder().decode(data)) as unknown;
    }
    if (typeof data === 'string' && data.trim().startsWith('{')) {
      return JSON.parse(data) as unknown;
    }
  } catch {
    return null;
  }
  return data;
}

/** Asynchronous normalisation: also decodes Blob / ArrayBuffer / text error bodies. */
export async function normalizeApiError(error: unknown): Promise<ApiError> {
  if (axios.isAxiosError(error) && error.response) {
    return fromAxiosError(error, await readErrorBody(error.response.data));
  }
  return toApiError(error);
}

/** Drops undefined / null / empty-string values so they are not sent as query parameters. */
export function cleanParams<T extends object>(params: T | undefined): Partial<T> | undefined {
  if (!params) return undefined;
  const entries = Object.entries(params).filter(
    ([, value]) => value !== undefined && value !== null && value !== '',
  );
  return entries.length ? (Object.fromEntries(entries) as Partial<T>) : undefined;
}

/* ---------------------------------------------------------------------------------------------- */

export const http = axios.create({
  baseURL: '/api',
  timeout: DEFAULT_TIMEOUT_MS,
  headers: { Accept: 'application/json' },
  // FastAPI expects repeated keys (`a=1&a=2`), not `a[]=1`.
  paramsSerializer: { indexes: null },
});

http.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token && !config.headers.has('Authorization')) {
    config.headers.set('Authorization', `Bearer ${token}`);
  }
  return config;
});

function sentBearerToken(error: unknown): boolean {
  if (!axios.isAxiosError(error) || !error.config) return false;
  const value = error.config.headers?.get?.('Authorization');
  return typeof value === 'string' && value.startsWith('Bearer ');
}

http.interceptors.response.use(undefined, async (error: unknown) => {
  const apiError = await normalizeApiError(error);
  const skip = axios.isAxiosError(error) && error.config?.skipUnauthorizedEvent === true;
  if (
    apiError.status === 401 &&
    !skip &&
    apiError.code !== 'invalid_credentials' &&
    sentBearerToken(error)
  ) {
    emitUnauthorized();
  }
  throw apiError;
});

/* ---------------------------------------------------------------------------------------------- */

/** Extracts the file name from a Content-Disposition header (RFC 6266 / 5987). */
export function filenameFromContentDisposition(header: unknown): string | null {
  if (typeof header !== 'string' || !header) return null;
  const extended = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(header);
  if (extended?.[1]) {
    try {
      return decodeURIComponent(extended[1].trim().replace(/^"|"$/g, ''));
    } catch {
      // fall through to the plain parameter
    }
  }
  const plain = /filename\s*=\s*("([^"]*)"|[^;]+)/.exec(header);
  const value = plain?.[2] ?? plain?.[1];
  return value ? value.trim().replace(/^"|"$/g, '') : null;
}

export interface DownloadedFile {
  blob: Blob;
  filename: string | null;
  contentType: string | null;
}

function headerValue(
  headers: RawAxiosResponseHeaders | AxiosResponseHeaders,
  name: string,
): string | null {
  const value: unknown = headers[name];
  return typeof value === 'string' ? value : null;
}

/** Authenticated binary GET (decrypted documents). */
export async function getBlob(url: string, params?: object): Promise<DownloadedFile> {
  const response = await http.get<Blob>(url, {
    params: cleanParams(params),
    responseType: 'blob',
    timeout: UPLOAD_TIMEOUT_MS,
  });
  return {
    blob: response.data,
    filename: filenameFromContentDisposition(headerValue(response.headers, 'content-disposition')),
    contentType: headerValue(response.headers, 'content-type'),
  };
}
