import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type {
  AdminAuditFilters,
  AdminCenterFilters,
  AdminStats,
  AdminUserFilters,
  AdminUserUpdate,
  AuditLogOut,
  CenterCreate,
  CenterOut,
  CenterVerificationIn,
  DoctorVerificationIn,
  Page,
  ServiceCreate,
  ServiceOut,
  ServiceUpdate,
  UserOut,
} from '@/types/api';

import { cleanParams, http } from '../http';
import type { QueryHookOptions } from './common';
import { directoryKeys } from './directory';

/**
 * PUT /admin/centers/{id} body. The API's CenterUpdate is a FULL replacement in which
 * `languages`, `verification_status` and `is_active` are required (backend/app/schemas/directory.py),
 * so an omitted field can never silently un-verify, re-activate or wipe a centre. Stricter than
 * `CenterUpdate` in types/api.ts, which marks them optional.
 */
export type CenterReplace = CenterCreate &
  Required<Pick<CenterCreate, 'languages' | 'verification_status'>> & { is_active: boolean };

/** Administration (admin role only). Admins never receive medical content from any endpoint. */
export const adminKeys = {
  all: ['admin'] as const,
  stats: () => [...adminKeys.all, 'stats'] as const,
  users: () => [...adminKeys.all, 'users'] as const,
  userList: (filters: AdminUserFilters = {}) => [...adminKeys.users(), filters] as const,
  centers: () => [...adminKeys.all, 'centers'] as const,
  centerList: (filters: AdminCenterFilters = {}) => [...adminKeys.centers(), filters] as const,
  audit: (filters: AdminAuditFilters = {}) => [...adminKeys.all, 'audit', filters] as const,
};

export async function getAdminStats(): Promise<AdminStats> {
  const { data } = await http.get<AdminStats>('/admin/stats');
  return data;
}

export async function listAdminUsers(filters: AdminUserFilters = {}): Promise<Page<UserOut>> {
  const { data } = await http.get<Page<UserOut>>('/admin/users', { params: cleanParams(filters) });
  return data;
}

/** 400 `cannot_modify_self`. */
export async function updateAdminUser(userId: number, input: AdminUserUpdate): Promise<UserOut> {
  const { data } = await http.patch<UserOut>(`/admin/users/${userId}`, input);
  return data;
}

export async function setDoctorVerification(
  userId: number,
  input: DoctorVerificationIn,
): Promise<UserOut> {
  const { data } = await http.post<UserOut>(`/admin/doctors/${userId}/verification`, input);
  return data;
}

export async function listAdminCenters(filters: AdminCenterFilters = {}): Promise<Page<CenterOut>> {
  const { data } = await http.get<Page<CenterOut>>('/admin/centers', {
    params: cleanParams(filters),
  });
  return data;
}

export async function createCenter(input: CenterCreate): Promise<CenterOut> {
  const { data } = await http.post<CenterOut>('/admin/centers', input);
  return data;
}

/** Full replacement (PUT). */
export async function updateCenter(centerId: number, input: CenterReplace): Promise<CenterOut> {
  const { data } = await http.put<CenterOut>(`/admin/centers/${centerId}`, input);
  return data;
}

/** Soft delete (`is_active=false`). */
export async function deleteCenter(centerId: number): Promise<void> {
  await http.delete(`/admin/centers/${centerId}`);
}

export async function setCenterVerification(
  centerId: number,
  input: CenterVerificationIn,
): Promise<CenterOut> {
  const { data } = await http.post<CenterOut>(`/admin/centers/${centerId}/verification`, input);
  return data;
}

export async function createService(centerId: number, input: ServiceCreate): Promise<ServiceOut> {
  const { data } = await http.post<ServiceOut>(`/admin/centers/${centerId}/services`, input);
  return data;
}

/** Full replacement (PUT). */
export async function updateService(serviceId: number, input: ServiceUpdate): Promise<ServiceOut> {
  const { data } = await http.put<ServiceOut>(`/admin/services/${serviceId}`, input);
  return data;
}

/** Soft delete. */
export async function deleteService(serviceId: number): Promise<void> {
  await http.delete(`/admin/services/${serviceId}`);
}

export async function listAdminAudit(filters: AdminAuditFilters = {}): Promise<Page<AuditLogOut>> {
  const { data } = await http.get<Page<AuditLogOut>>('/admin/audit', {
    params: cleanParams(filters),
  });
  return data;
}

/* Hooks --------------------------------------------------------------------------------------- */

export function useAdminStats(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: adminKeys.stats(), queryFn: getAdminStats, ...options });
}

export function useAdminUsers(filters: AdminUserFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: adminKeys.userList(filters),
    queryFn: () => listAdminUsers(filters),
    placeholderData: keepPreviousData,
    ...options,
  });
}

export function useAdminCenters(filters: AdminCenterFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: adminKeys.centerList(filters),
    queryFn: () => listAdminCenters(filters),
    placeholderData: keepPreviousData,
    ...options,
  });
}

export function useAdminAudit(filters: AdminAuditFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: adminKeys.audit(filters),
    queryFn: () => listAdminAudit(filters),
    placeholderData: keepPreviousData,
    ...options,
  });
}

function useInvalidateUsers() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: adminKeys.users() });
    void queryClient.invalidateQueries({ queryKey: adminKeys.stats() });
  };
}

/** Centre / service changes also refresh the public directory caches. */
function useInvalidateCenters() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: adminKeys.centers() });
    void queryClient.invalidateQueries({ queryKey: adminKeys.stats() });
    void queryClient.invalidateQueries({ queryKey: directoryKeys.all });
  };
}

export function useUpdateAdminUser() {
  const invalidate = useInvalidateUsers();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: AdminUserUpdate }) =>
      updateAdminUser(id, input),
    onSuccess: invalidate,
  });
}

export function useSetDoctorVerification() {
  const invalidate = useInvalidateUsers();
  return useMutation({
    mutationFn: ({ userId, input }: { userId: number; input: DoctorVerificationIn }) =>
      setDoctorVerification(userId, input),
    onSuccess: invalidate,
  });
}

export function useCreateCenter() {
  const invalidate = useInvalidateCenters();
  return useMutation({ mutationFn: createCenter, onSuccess: invalidate });
}

export function useUpdateCenter() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: CenterReplace }) => updateCenter(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteCenter() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: (centerId: number) => deleteCenter(centerId),
    onSuccess: invalidate,
  });
}

export function useSetCenterVerification() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: ({ centerId, input }: { centerId: number; input: CenterVerificationIn }) =>
      setCenterVerification(centerId, input),
    onSuccess: invalidate,
  });
}

export function useCreateService() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: ({ centerId, input }: { centerId: number; input: ServiceCreate }) =>
      createService(centerId, input),
    onSuccess: invalidate,
  });
}

export function useUpdateService() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: ServiceUpdate }) => updateService(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteService() {
  const invalidate = useInvalidateCenters();
  return useMutation({
    mutationFn: (serviceId: number) => deleteService(serviceId),
    onSuccess: invalidate,
  });
}
