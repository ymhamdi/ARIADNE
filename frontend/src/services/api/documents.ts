import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { AxiosProgressEvent } from 'axios';

import type {
  DocumentDetailOut,
  DocumentFilters,
  DocumentOut,
  DocumentUpdate,
  DocumentUploadIn,
  FileDisposition,
} from '@/types/api';

import { AI_TIMEOUT_MS, cleanParams, getBlob, http, UPLOAD_TIMEOUT_MS } from '../http';
import type { QueryHookOptions, TransferProgress } from './common';

export const documentKeys = {
  all: ['documents'] as const,
  lists: () => [...documentKeys.all, 'list'] as const,
  list: (filters: DocumentFilters) => [...documentKeys.lists(), filters] as const,
  details: () => [...documentKeys.all, 'detail'] as const,
  detail: (id: number) => [...documentKeys.details(), id] as const,
};

/* ------------------------------------------------------------------------------------------------
 * Plain functions
 * --------------------------------------------------------------------------------------------- */

/** Newest first. */
export async function listDocuments(filters: DocumentFilters = {}): Promise<DocumentOut[]> {
  const { data } = await http.get<DocumentOut[]>('/documents', { params: cleanParams(filters) });
  return data;
}

/** 404 `document_not_found`. */
export async function getDocument(documentId: number): Promise<DocumentDetailOut> {
  const { data } = await http.get<DocumentDetailOut>(`/documents/${documentId}`);
  return data;
}

function toProgress(event: AxiosProgressEvent): TransferProgress {
  const total = event.total ?? null;
  return {
    loaded: event.loaded,
    total,
    percent: total ? Math.min(100, Math.round((event.loaded / total) * 100)) : null,
  };
}

/**
 * Multipart upload. Errors: 413 `file_too_large`, 415 `unsupported_file_type`,
 * 422 `invalid_file`. Accepted: PDF, JPEG, PNG, WEBP (checked by magic bytes server-side).
 */
export async function uploadDocument(
  input: DocumentUploadIn,
  onProgress?: (progress: TransferProgress) => void,
): Promise<DocumentDetailOut> {
  const form = new FormData();
  const filename = input.file instanceof File ? input.file.name : 'document';
  form.append('file', input.file, filename);
  form.append('title', input.title);
  form.append('category', input.category);
  if (input.document_date) form.append('document_date', input.document_date);
  if (input.notes) form.append('notes', input.notes);
  if (input.consultation_id != null) form.append('consultation_id', String(input.consultation_id));
  if (input.manual_text) form.append('manual_text', input.manual_text);

  const { data } = await http.post<DocumentDetailOut>('/documents', form, {
    timeout: UPLOAD_TIMEOUT_MS,
    onUploadProgress: onProgress ? (event) => onProgress(toProgress(event)) : undefined,
  });
  return data;
}

/** Changing `text_content` sets text_source="manual" and clears the AI summary. */
export async function updateDocument(
  documentId: number,
  input: DocumentUpdate,
): Promise<DocumentDetailOut> {
  const { data } = await http.patch<DocumentDetailOut>(`/documents/${documentId}`, input);
  return data;
}

/** Removes the file and its grant links. */
export async function deleteDocument(documentId: number): Promise<void> {
  await http.delete(`/documents/${documentId}`);
}

/** Re-runs PDF text extraction / OCR. */
export async function extractDocumentText(documentId: number): Promise<DocumentDetailOut> {
  const { data } = await http.post<DocumentDetailOut>(`/documents/${documentId}/extract-text`);
  return data;
}

/** Grounded AI summary. 409 `no_text_available` + the AI errors of the navigator. */
export async function summarizeDocument(documentId: number): Promise<DocumentDetailOut> {
  const { data } = await http.post<DocumentDetailOut>(
    `/documents/${documentId}/summarize`,
    undefined,
    { timeout: AI_TIMEOUT_MS },
  );
  return data;
}

/* ------------------------------------------------------------------------------------------------
 * Files: decrypted download through authenticated endpoints, then open or save locally
 * --------------------------------------------------------------------------------------------- */

const OBJECT_URL_LIFETIME_MS = 60_000;

/** Triggers a "Save as" of a blob. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.rel = 'noopener';
  link.style.display = 'none';
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), OBJECT_URL_LIFETIME_MS);
}

export interface OpenFileOptions {
  /** `inline` opens a new tab (PDF / image viewer), `attachment` saves the file. */
  disposition: FileDisposition;
  /** Used when the server sends no Content-Disposition file name. */
  fallbackFilename: string;
}

/**
 * Downloads an authenticated file and opens or saves it. Call it directly from a click handler:
 * for `inline`, the new tab is opened synchronously (before the download) so pop-up blockers
 * allow it; if the browser still blocks it, the file is saved instead.
 */
export async function openOrSaveFile(
  url: string,
  { disposition, fallbackFilename }: OpenFileOptions,
): Promise<void> {
  const viewer = disposition === 'inline' ? window.open('', '_blank') : null;
  // 'noopener' would make window.open return null and break the blob hand-off below, so cut the
  // back-reference by hand: the new tab cannot reach or navigate this one (reverse tabnabbing).
  if (viewer) viewer.opener = null;
  try {
    const file = await getBlob(url, { disposition });
    const filename = file.filename ?? fallbackFilename;
    if (disposition === 'inline' && viewer && !viewer.closed) {
      const objectUrl = URL.createObjectURL(file.blob);
      viewer.location.href = objectUrl;
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), OBJECT_URL_LIFETIME_MS);
      return;
    }
    saveBlob(file.blob, filename);
  } catch (error) {
    viewer?.close();
    throw error;
  }
}

/** Opens (inline) or saves (attachment) the patient's own decrypted document. */
export function openDocumentFile(
  document: Pick<DocumentOut, 'id' | 'original_filename'>,
  disposition: FileDisposition = 'inline',
): Promise<void> {
  return openOrSaveFile(`/documents/${document.id}/file`, {
    disposition,
    fallbackFilename: document.original_filename,
  });
}

/* ------------------------------------------------------------------------------------------------
 * Hooks
 * --------------------------------------------------------------------------------------------- */

export function useDocuments(filters: DocumentFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: documentKeys.list(filters),
    queryFn: () => listDocuments(filters),
    ...options,
  });
}

export function useDocument(documentId: number | undefined, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: documentKeys.detail(documentId ?? 0),
    queryFn: () => getDocument(documentId ?? 0),
    ...options,
    enabled: documentId !== undefined && (options.enabled ?? true),
  });
}

/** Invalidates what a document change can affect (lists, timeline, grants, preparations). */
function useInvalidateDocumentRelated() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: documentKeys.lists() });
    void queryClient.invalidateQueries({ queryKey: ['care'] });
    void queryClient.invalidateQueries({ queryKey: ['sharing'] });
    void queryClient.invalidateQueries({ queryKey: ['preparations'] });
  };
}

export function useUploadDocument(options: { onProgress?: (p: TransferProgress) => void } = {}) {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateDocumentRelated();
  return useMutation({
    mutationFn: (input: DocumentUploadIn) => uploadDocument(input, options.onProgress),
    onSuccess: (document) => {
      queryClient.setQueryData(documentKeys.detail(document.id), document);
      invalidate();
    },
  });
}

export function useUpdateDocument() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateDocumentRelated();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: DocumentUpdate }) => updateDocument(id, input),
    onSuccess: (document) => {
      queryClient.setQueryData(documentKeys.detail(document.id), document);
      invalidate();
    },
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateDocumentRelated();
  return useMutation({
    mutationFn: (documentId: number) => deleteDocument(documentId),
    onSuccess: (_data, documentId) => {
      queryClient.removeQueries({ queryKey: documentKeys.detail(documentId) });
      invalidate();
    },
  });
}

export function useExtractDocumentText() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: number) => extractDocumentText(documentId),
    onSuccess: (document) => {
      queryClient.setQueryData(documentKeys.detail(document.id), document);
      void queryClient.invalidateQueries({ queryKey: documentKeys.lists() });
    },
  });
}

export function useSummarizeDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: number) => summarizeDocument(documentId),
    onSuccess: (document) => {
      queryClient.setQueryData(documentKeys.detail(document.id), document);
      void queryClient.invalidateQueries({ queryKey: documentKeys.lists() });
    },
  });
}
