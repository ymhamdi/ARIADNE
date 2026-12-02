import { MutationCache, QueryClient } from '@tanstack/react-query';

import { aiKeys } from './api/ai';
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

/** The local model is down or not pulled: the header AI status must not keep saying "connected". */
const AI_DOWN_CODES = new Set(['ai_unavailable', 'ai_model_missing']);

export function createQueryClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    mutationCache: new MutationCache({
      onError: (error) => {
        // Refresh the AI status now instead of waiting for its 60 s poll.
        if (AI_DOWN_CODES.has(toApiError(error).code)) {
          void client.invalidateQueries({ queryKey: aiKeys.status() });
        }
      },
    }),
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
  return client;
}

export const queryClient = createQueryClient();
