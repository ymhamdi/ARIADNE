/**
 * Test-only fake transport for the shared axios client: real hooks, real interceptors, no network.
 *
 *   const api = installFakeApi({ 'GET /sharing/grants': () => [grant] });
 *   ... api.calls (method, url, params, data) ... api.restore();
 */
import {
  AxiosError,
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios';

import { http } from '@/services/http';

export interface FakeRequest {
  method: string;
  url: string;
  params: unknown;
  data: unknown;
}

/** Throw it from a handler to answer with the API error envelope. */
export class FakeHttpError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

type Handler = (request: FakeRequest) => unknown;

function respond(config: InternalAxiosRequestConfig, status: number, data: unknown): AxiosResponse {
  return { data, status, statusText: String(status), headers: {}, config };
}

export function installFakeApi(routes: Record<string, Handler>) {
  const calls: FakeRequest[] = [];
  const original = http.defaults.adapter;
  const adapter: AxiosAdapter = async (config) => {
    const method = (config.method ?? 'get').toUpperCase();
    const url = config.url ?? '';
    const request: FakeRequest = {
      method,
      url,
      params: config.params,
      data: typeof config.data === 'string' ? (JSON.parse(config.data) as unknown) : config.data,
    };
    calls.push(request);
    const handler = routes[`${method} ${url}`];
    const fail = (status: number, code: string, message: string) =>
      new AxiosError(
        message,
        'ERR_BAD_RESPONSE',
        config,
        null,
        respond(config, status, { error: { code, message } }),
      );
    if (!handler) throw fail(500, 'not_mocked', `${method} ${url} non simulé`);
    try {
      return respond(config, method === 'DELETE' ? 204 : 200, handler(request));
    } catch (error) {
      if (error instanceof FakeHttpError) throw fail(error.status, error.code, error.message);
      throw error;
    }
  };
  http.defaults.adapter = adapter;
  return {
    calls,
    restore: () => {
      http.defaults.adapter = original;
    },
  };
}
