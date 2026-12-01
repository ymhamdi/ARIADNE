import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type { CenterFilters, CenterOut, GovernorateOut, Page, SpecialtyOut } from '@/types/api';

import { cleanParams, http } from '../http';
import type { QueryHookOptions } from './common';

const REFERENCE_STALE_TIME = 60 * 60 * 1000;

export const directoryKeys = {
  all: ['directory'] as const,
  centers: () => [...directoryKeys.all, 'centers'] as const,
  centerList: (filters: CenterFilters) => [...directoryKeys.centers(), 'list', filters] as const,
  center: (id: number) => [...directoryKeys.centers(), 'detail', id] as const,
  specialties: () => [...directoryKeys.all, 'specialties'] as const,
  governorates: () => [...directoryKeys.all, 'governorates'] as const,
};

/** Active centres only. */
export async function listCenters(filters: CenterFilters = {}): Promise<Page<CenterOut>> {
  const { data } = await http.get<Page<CenterOut>>('/directory/centers', {
    params: cleanParams(filters),
  });
  return data;
}

/** 404 `center_not_found`. */
export async function getCenter(centerId: number): Promise<CenterOut> {
  const { data } = await http.get<CenterOut>(`/directory/centers/${centerId}`);
  return data;
}

/** Public endpoint (used by the registration form). */
export async function listSpecialties(): Promise<SpecialtyOut[]> {
  const { data } = await http.get<SpecialtyOut[]>('/directory/specialties');
  return data;
}

/** Public endpoint: the 24 governorates with reference coordinates. */
export async function listGovernorates(): Promise<GovernorateOut[]> {
  const { data } = await http.get<GovernorateOut[]>('/directory/governorates');
  return data;
}

export function useCenters(filters: CenterFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: directoryKeys.centerList(filters),
    queryFn: () => listCenters(filters),
    placeholderData: keepPreviousData,
    ...options,
  });
}

export function useCenter(centerId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: directoryKeys.center(centerId ?? 0),
    queryFn: () => getCenter(centerId ?? 0),
    ...options,
    enabled: centerId !== undefined && (options.enabled ?? true),
  });
}

export function useSpecialties(options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: directoryKeys.specialties(),
    queryFn: listSpecialties,
    staleTime: REFERENCE_STALE_TIME,
    ...options,
  });
}

export function useGovernorates(options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: directoryKeys.governorates(),
    queryFn: listGovernorates,
    staleTime: REFERENCE_STALE_TIME,
    ...options,
  });
}
