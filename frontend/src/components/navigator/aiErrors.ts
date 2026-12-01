import { NAVIGATOR_AI_ERROR_CODES } from '@/services/api/navigator';
import { toApiError } from '@/services/http';

/** AI failures (server codes + the client-side timeout) that must lead to a non-AI path. */
export const AI_FAILURE_CODES = [...NAVIGATOR_AI_ERROR_CODES, 'timeout'] as const;
export type AIFailureCode = (typeof AI_FAILURE_CODES)[number];

/** The AI step failed (Ollama down, model missing, timeout, invalid output), or null. */
export function getAIFailureCode(error: unknown): AIFailureCode | null {
  if (error === null || error === undefined) return null;
  const { code } = toApiError(error);
  return (AI_FAILURE_CODES as readonly string[]).includes(code) ? (code as AIFailureCode) : null;
}
