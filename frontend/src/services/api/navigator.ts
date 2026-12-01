import { useMutation } from '@tanstack/react-query';

import type { NavigatorResponse, NavigatorSearchIn } from '@/types/api';

import { AI_TIMEOUT_MS, http } from '../http';

/**
 * AI mode (`{query}`) or structured mode (`{criteria}`, no LLM).
 * Errors: 503 `ai_unavailable` / `ai_model_missing`, 504 `ai_timeout`, 502 `ai_invalid_output`,
 * 422. On an AI error, offer the structured search — never fake results.
 */
export async function searchNavigator(input: NavigatorSearchIn): Promise<NavigatorResponse> {
  const { data } = await http.post<NavigatorResponse>('/navigator/search', input, {
    timeout: 'query' in input && input.query !== undefined ? AI_TIMEOUT_MS : undefined,
  });
  return data;
}

/** AI error codes that should switch the UI to the structured (non-AI) search. */
export const NAVIGATOR_AI_ERROR_CODES = [
  'ai_unavailable',
  'ai_model_missing',
  'ai_timeout',
  'ai_invalid_output',
] as const;

/** A search is a POST that is not cached: use `mutate(input)` and read `data`. */
export function useNavigatorSearch() {
  return useMutation({ mutationFn: searchNavigator });
}
