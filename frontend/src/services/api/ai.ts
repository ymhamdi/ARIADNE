import { useQuery } from '@tanstack/react-query';

import type { AIStatusOut, HealthOut } from '@/types/api';

import { http } from '../http';
import type { QueryHookOptions } from './common';

export const aiKeys = {
  all: ['ai'] as const,
  status: () => [...aiKeys.all, 'status'] as const,
  health: () => ['health'] as const,
};

/** Any signed-in role. Reachability of Ollama and whether the configured model is pulled. */
export async function getAIStatus(): Promise<AIStatusOut> {
  const { data } = await http.get<AIStatusOut>('/ai/status');
  return data;
}

/** Public. */
export async function getHealth(): Promise<HealthOut> {
  const { data } = await http.get<HealthOut>('/health');
  return data;
}

export function useAIStatus(options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: aiKeys.status(),
    queryFn: getAIStatus,
    refetchInterval: 60_000,
    ...options,
  });
}

export function useHealth(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: aiKeys.health(), queryFn: getHealth, ...options });
}
