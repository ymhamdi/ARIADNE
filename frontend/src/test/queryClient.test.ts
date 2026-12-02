import { describe, expect, it } from 'vitest';

import { aiKeys } from '@/services/api/ai';
import { ApiError } from '@/services/http';
import { createQueryClient } from '@/services/queryClient';

async function failMutation(code: string, status: number) {
  const client = createQueryClient();
  client.setQueryData(aiKeys.status(), { available: true });
  const mutation = client.getMutationCache().build(client, {
    mutationFn: () => Promise.reject(new ApiError({ status, code, message: 'Échec' })),
  });
  await expect(mutation.execute(undefined)).rejects.toThrow('Échec');
  return client.getQueryState(aiKeys.status())?.isInvalidated;
}

describe('createQueryClient', () => {
  // E2E QA 2026-12-01: with Ollama stopped the navigator showed "IA locale indisponible" while the
  // header still said "IA locale connectée" until the next 60 s poll.
  it('refreshes the AI status when an AI call reports the model unavailable', async () => {
    expect(await failMutation('ai_unavailable', 503)).toBe(true);
    expect(await failMutation('ai_model_missing', 503)).toBe(true);
  });

  it('leaves the AI status alone for other failures', async () => {
    expect(await failMutation('validation_error', 422)).toBe(false);
  });
});
