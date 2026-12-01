import { ACCEPTED_DOCUMENT_MIME_TYPES } from '@/types/api';

/**
 * Client-side pre-checks of an upload. The server stays the authority: it checks the real
 * content (magic bytes) and its own MAX_UPLOAD_MB (default 10, the value mirrored here).
 */
export const MAX_UPLOAD_MB = 10;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

const EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png', '.webp'];

/** `accept` attribute of the file input. */
export const DOCUMENT_ACCEPT = [...ACCEPTED_DOCUMENT_MIME_TYPES, ...EXTENSIONS].join(',');

export type DocumentFileProblem = 'fileEmpty' | 'fileType' | 'fileSize';

/** i18n key suffix (`documents:validation.<problem>`) or null when the file looks acceptable. */
export function checkDocumentFile(
  file: Pick<File, 'name' | 'size' | 'type'>,
): DocumentFileProblem | null {
  const name = file.name.toLowerCase();
  const typeAccepted = file.type
    ? (ACCEPTED_DOCUMENT_MIME_TYPES as readonly string[]).includes(file.type)
    : EXTENSIONS.some((extension) => name.endsWith(extension));
  if (!typeAccepted) return 'fileType';
  if (file.size === 0) return 'fileEmpty';
  if (file.size > MAX_UPLOAD_BYTES) return 'fileSize';
  return null;
}

/** "350 ko", "1,2 Mo" (French units). */
export function formatFileSize(bytes: number, language = 'fr'): string {
  const format = (value: number, digits: number) =>
    new Intl.NumberFormat(language, { maximumFractionDigits: digits }).format(value);
  if (bytes < 1024) return `${format(bytes, 0)} o`;
  if (bytes < 1024 * 1024) return `${format(bytes / 1024, 0)} ko`;
  return `${format(bytes / (1024 * 1024), 1)} Mo`;
}

/** Today as "YYYY-MM-DD" in the user's local calendar (for `max` and "not in the future"). */
export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}
