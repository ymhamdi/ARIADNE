import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type {
  AuditLogOut,
  CarePlanCreate,
  CarePlanOut,
  DocumentDetailOut,
  DocumentOut,
  FileDisposition,
  FollowUpOut,
  PreparationOut,
  SharedPatientDetail,
  SharedPatientSummary,
} from '@/types/api';

import { http } from '../http';
import type { QueryHookOptions } from './common';
import { openOrSaveFile } from './documents';

/**
 * Shared data, doctor / caregiver side. Every read is checked against an ACTIVE grant and
 * audited server-side; a revoked or expired grant answers 404 `no_active_grant` /
 * `document_not_found` (also when the item was never granted).
 */
export const sharedKeys = {
  all: ['shared'] as const,
  patients: () => [...sharedKeys.all, 'patients'] as const,
  patient: (patientId: number) => [...sharedKeys.patients(), patientId] as const,
  patientDocuments: (patientId: number) => [...sharedKeys.patient(patientId), 'documents'] as const,
  patientPreparations: (patientId: number) =>
    [...sharedKeys.patient(patientId), 'preparations'] as const,
  followup: (patientId: number) => [...sharedKeys.patient(patientId), 'followup'] as const,
  document: (documentId: number) => [...sharedKeys.all, 'document', documentId] as const,
  preparation: (preparationId: number) =>
    [...sharedKeys.all, 'preparation', preparationId] as const,
  accessHistory: () => [...sharedKeys.all, 'access-history'] as const,
};

/** Patients with an active grant to me. */
export async function listSharedPatients(): Promise<SharedPatientSummary[]> {
  const { data } = await http.get<SharedPatientSummary[]>('/shared/patients');
  return data;
}

/** 404 `no_active_grant`. */
export async function getSharedPatient(patientId: number): Promise<SharedPatientDetail> {
  const { data } = await http.get<SharedPatientDetail>(`/shared/patients/${patientId}`);
  return data;
}

/** Granted documents only. */
export async function listSharedPatientDocuments(patientId: number): Promise<DocumentOut[]> {
  const { data } = await http.get<DocumentOut[]>(`/shared/patients/${patientId}/documents`);
  return data;
}

/** 404 `document_not_found` (also when not granted). */
export async function getSharedDocument(documentId: number): Promise<DocumentDetailOut> {
  const { data } = await http.get<DocumentDetailOut>(`/shared/documents/${documentId}`);
  return data;
}

/**
 * Opens (inline) or saves (attachment) a shared file. 403 `download_not_permitted` when the
 * grant does not allow downloads. Call from a click handler (see openOrSaveFile).
 */
export function openSharedDocumentFile(
  document: Pick<DocumentOut, 'id' | 'original_filename'>,
  disposition: FileDisposition = 'inline',
): Promise<void> {
  return openOrSaveFile(`/shared/documents/${document.id}/file`, {
    disposition,
    fallbackFilename: document.original_filename,
  });
}

/** Granted + `ready` only; `ai_draft` and `inputs` are omitted (null / empty). */
export async function listSharedPatientPreparations(patientId: number): Promise<PreparationOut[]> {
  const { data } = await http.get<PreparationOut[]>(`/shared/patients/${patientId}/preparations`);
  return data;
}

export async function getSharedPreparation(preparationId: number): Promise<PreparationOut> {
  const { data } = await http.get<PreparationOut>(`/shared/preparations/${preparationId}`);
  return data;
}

/** 403 `followup_not_shared`. */
export async function getSharedFollowUp(patientId: number): Promise<FollowUpOut> {
  const { data } = await http.get<FollowUpOut>(`/shared/patients/${patientId}/followup`);
  return data;
}

/** Doctor with `can_add_careplan` only — 403 `careplan_not_permitted`. */
export async function createSharedCarePlan(
  patientId: number,
  input: CarePlanCreate,
): Promise<CarePlanOut> {
  const { data } = await http.post<CarePlanOut>(`/shared/patients/${patientId}/care-plans`, input);
  return data;
}

/** My own accesses, newest first, max 200. */
export async function listAccessHistory(): Promise<AuditLogOut[]> {
  const { data } = await http.get<AuditLogOut[]>('/shared/access-history');
  return data;
}

function idOrZero(id: number | undefined): number {
  return id ?? 0;
}

export function useSharedPatients(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: sharedKeys.patients(), queryFn: listSharedPatients, ...options });
}

export function useSharedPatient(patientId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: sharedKeys.patient(idOrZero(patientId)),
    queryFn: () => getSharedPatient(idOrZero(patientId)),
    ...options,
    enabled: patientId !== undefined && (options.enabled ?? true),
  });
}

export function useSharedPatientDocuments(
  patientId: number | undefined,
  options: QueryHookOptions = {},
) {
  return useQuery({
    queryKey: sharedKeys.patientDocuments(idOrZero(patientId)),
    queryFn: () => listSharedPatientDocuments(idOrZero(patientId)),
    ...options,
    enabled: patientId !== undefined && (options.enabled ?? true),
  });
}

export function useSharedDocument(documentId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: sharedKeys.document(idOrZero(documentId)),
    queryFn: () => getSharedDocument(idOrZero(documentId)),
    ...options,
    enabled: documentId !== undefined && (options.enabled ?? true),
  });
}

export function useSharedPatientPreparations(
  patientId: number | undefined,
  options: QueryHookOptions = {},
) {
  return useQuery({
    queryKey: sharedKeys.patientPreparations(idOrZero(patientId)),
    queryFn: () => listSharedPatientPreparations(idOrZero(patientId)),
    ...options,
    enabled: patientId !== undefined && (options.enabled ?? true),
  });
}

export function useSharedPreparation(
  preparationId: number | undefined,
  options: QueryHookOptions = {},
) {
  return useQuery({
    queryKey: sharedKeys.preparation(idOrZero(preparationId)),
    queryFn: () => getSharedPreparation(idOrZero(preparationId)),
    ...options,
    enabled: preparationId !== undefined && (options.enabled ?? true),
  });
}

export function useSharedFollowUp(patientId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: sharedKeys.followup(idOrZero(patientId)),
    queryFn: () => getSharedFollowUp(idOrZero(patientId)),
    ...options,
    enabled: patientId !== undefined && (options.enabled ?? true),
  });
}

export function useCreateSharedCarePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ patientId, input }: { patientId: number; input: CarePlanCreate }) =>
      createSharedCarePlan(patientId, input),
    onSuccess: (_carePlan, { patientId }) => {
      void queryClient.invalidateQueries({ queryKey: sharedKeys.followup(patientId) });
    },
  });
}

export function useAccessHistory(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: sharedKeys.accessHistory(), queryFn: listAccessHistory, ...options });
}
