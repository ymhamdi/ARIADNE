import { QueryClient } from '@tanstack/react-query';

import { ApiError, toApiError } from './http';

declare module '@tanstack/react-query' {
  interface Register {
    /** Every query / mutation error is an ApiError (see services/http.ts). */
    defaultError: ApiError;
  }
}

const MAX_RETRIES = 2;

/** No retry on 4xx (the request itself is wrong or forbidden); network/5xx: up to 2 retries. */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  const { status, code } = toApiError(error);
  if (code === 'request_cancelled') return false;
  if (status >= 400 && status < 500) return false;
  return failureCount < MAX_RETRIES;
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: shouldRetry,
      },
      mutations: {
        retry: false,
      },
    },
  });
}

export const queryClient = createQueryClient();
