import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type { AuditLogOut, Page, PageParams } from '@/types/api';

import { cleanParams, http } from '../http';
import type { QueryHookOptions } from './common';

export const auditKeys = {
  all: ['audit'] as const,
  mine: (params: PageParams = {}) => [...auditKeys.all, 'mine', params] as const,
};

/** Events about my data (`patient_id = me`) or performed by me. Details never hold medical content. */
export async function listMyAudit(params: PageParams = {}): Promise<Page<AuditLogOut>> {
  const { data } = await http.get<Page<AuditLogOut>>('/audit/mine', {
    params: cleanParams(params),
  });
  return data;
}

export function useMyAudit(params: PageParams = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: auditKeys.mine(params),
    queryFn: () => listMyAudit(params),
    placeholderData: keepPreviousData,
    ...options,
  });
}
