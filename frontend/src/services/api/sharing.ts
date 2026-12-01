import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type {
  DoctorSearchItem,
  GrantCreate,
  GrantFilters,
  GrantOut,
  GrantUpdate,
} from '@/types/api';

import { cleanParams, http } from '../http';
import { auditKeys } from './audit';
import type { QueryHookOptions } from './common';

/**
 * Consent-based sharing, patient side. A grantee must be a verified doctor or a caregiver;
 * `can_add_careplan` is only allowed for doctors. One active grant per (patient, grantee).
 */
export const sharingKeys = {
  all: ['sharing'] as const,
  grants: () => [...sharingKeys.all, 'grants'] as const,
  grantList: (filters: GrantFilters = {}) => [...sharingKeys.grants(), 'list', filters] as const,
  grant: (id: number) => [...sharingKeys.grants(), 'detail', id] as const,
  doctors: (q: string) => [...sharingKeys.all, 'doctors', q] as const,
};

/** Verified doctors only; `q` must be ≥ 2 characters. */
export async function searchDoctors(q: string): Promise<DoctorSearchItem[]> {
  const { data } = await http.get<DoctorSearchItem[]>('/sharing/doctors', { params: { q } });
  return data;
}

export async function listGrants(filters: GrantFilters = {}): Promise<GrantOut[]> {
  const { data } = await http.get<GrantOut[]>('/sharing/grants', { params: cleanParams(filters) });
  return data;
}

/** 404 `grantee_not_found` / `document_not_found` · 409 `grant_already_active`. */
export async function createGrant(input: GrantCreate): Promise<GrantOut> {
  const { data } = await http.post<GrantOut>('/sharing/grants', input);
  return data;
}

export async function getGrant(grantId: number): Promise<GrantOut> {
  const { data } = await http.get<GrantOut>(`/sharing/grants/${grantId}`);
  return data;
}

/** 409 `grant_not_active`. */
export async function updateGrant(grantId: number, input: GrantUpdate): Promise<GrantOut> {
  const { data } = await http.patch<GrantOut>(`/sharing/grants/${grantId}`, input);
  return data;
}

/** Returns the grant with status `revoked`; takes effect on the grantee's next request. */
export async function revokeGrant(grantId: number): Promise<GrantOut> {
  const { data } = await http.post<GrantOut>(`/sharing/grants/${grantId}/revoke`);
  return data;
}

export const DOCTOR_SEARCH_MIN_LENGTH = 2;

export function useDoctorSearch(q: string, options: QueryHookOptions = {}) {
  const term = q.trim();
  return useQuery({
    queryKey: sharingKeys.doctors(term),
    queryFn: () => searchDoctors(term),
    ...options,
    enabled: term.length >= DOCTOR_SEARCH_MIN_LENGTH && (options.enabled ?? true),
  });
}

export function useGrants(filters: GrantFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: sharingKeys.grantList(filters),
    queryFn: () => listGrants(filters),
    ...options,
  });
}

export function useGrant(grantId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: sharingKeys.grant(grantId ?? 0),
    queryFn: () => getGrant(grantId ?? 0),
    ...options,
    enabled: grantId !== undefined && (options.enabled ?? true),
  });
}

function useStoreGrant() {
  const queryClient = useQueryClient();
  return (grant: GrantOut) => {
    queryClient.setQueryData(sharingKeys.grant(grant.id), grant);
    void queryClient.invalidateQueries({ queryKey: sharingKeys.grants() });
    void queryClient.invalidateQueries({ queryKey: auditKeys.all });
  };
}

export function useCreateGrant() {
  const store = useStoreGrant();
  return useMutation({ mutationFn: createGrant, onSuccess: store });
}

export function useUpdateGrant() {
  const store = useStoreGrant();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: GrantUpdate }) => updateGrant(id, input),
    onSuccess: store,
  });
}

export function useRevokeGrant() {
  const store = useStoreGrant();
  return useMutation({ mutationFn: (grantId: number) => revokeGrant(grantId), onSuccess: store });
}
