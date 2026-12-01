import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type { PreparationCreate, PreparationOut, PreparationUpdate } from '@/types/api';

import { AI_TIMEOUT_MS, http } from '../http';
import type { QueryHookOptions } from './common';

export const preparationKeys = {
  all: ['preparations'] as const,
  lists: () => [...preparationKeys.all, 'list'] as const,
  details: () => [...preparationKeys.all, 'detail'] as const,
  detail: (id: number) => [...preparationKeys.details(), id] as const,
};

export async function listPreparations(): Promise<PreparationOut[]> {
  const { data } = await http.get<PreparationOut[]>('/preparations');
  return data;
}

/** Status `draft`, no AI call. 404 if a referenced document/consultation is not the patient's. */
export async function createPreparation(input: PreparationCreate): Promise<PreparationOut> {
  const { data } = await http.post<PreparationOut>('/preparations', input);
  return data;
}

export async function getPreparation(preparationId: number): Promise<PreparationOut> {
  const { data } = await http.get<PreparationOut>(`/preparations/${preparationId}`);
  return data;
}

export async function updatePreparation(
  preparationId: number,
  input: PreparationUpdate,
): Promise<PreparationOut> {
  const { data } = await http.patch<PreparationOut>(`/preparations/${preparationId}`, input);
  return data;
}

export async function deletePreparation(preparationId: number): Promise<void> {
  await http.delete(`/preparations/${preparationId}`);
}

/**
 * Runs the AI organisation step: returns `ai_draft` (+ `content` initialised from it when empty
 * or `overwrite=true`). AI errors as the navigator (503 / 504 / 502).
 */
export async function generatePreparation(
  preparationId: number,
  options: { overwrite?: boolean } = {},
): Promise<PreparationOut> {
  const { data } = await http.post<PreparationOut>(
    `/preparations/${preparationId}/generate`,
    undefined,
    { params: { overwrite: options.overwrite ?? false }, timeout: AI_TIMEOUT_MS },
  );
  return data;
}

export function usePreparations(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: preparationKeys.lists(), queryFn: listPreparations, ...options });
}

export function usePreparation(preparationId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: preparationKeys.detail(preparationId ?? 0),
    queryFn: () => getPreparation(preparationId ?? 0),
    ...options,
    enabled: preparationId !== undefined && (options.enabled ?? true),
  });
}

function useStorePreparation() {
  const queryClient = useQueryClient();
  return (preparation: PreparationOut) => {
    queryClient.setQueryData(preparationKeys.detail(preparation.id), preparation);
    void queryClient.invalidateQueries({ queryKey: preparationKeys.lists() });
    // Grants list preparation titles; shared views list ready preparations.
    void queryClient.invalidateQueries({ queryKey: ['sharing'] });
  };
}

export function useCreatePreparation() {
  const store = useStorePreparation();
  return useMutation({ mutationFn: createPreparation, onSuccess: store });
}

export function useUpdatePreparation() {
  const store = useStorePreparation();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: PreparationUpdate }) =>
      updatePreparation(id, input),
    onSuccess: store,
  });
}

export function useGeneratePreparation() {
  const store = useStorePreparation();
  return useMutation({
    mutationFn: ({ id, overwrite }: { id: number; overwrite?: boolean }) =>
      generatePreparation(id, { overwrite }),
    onSuccess: store,
  });
}

export function useDeletePreparation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (preparationId: number) => deletePreparation(preparationId),
    onSuccess: (_data, preparationId) => {
      queryClient.removeQueries({ queryKey: preparationKeys.detail(preparationId) });
      void queryClient.invalidateQueries({ queryKey: preparationKeys.lists() });
      void queryClient.invalidateQueries({ queryKey: ['sharing'] });
    },
  });
}
