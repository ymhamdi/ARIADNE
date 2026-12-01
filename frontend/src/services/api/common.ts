/**
 * Shared helpers for the API modules (`src/services/api/<domain>.ts`).
 *
 * Every domain module exposes:
 *   - plain async functions (`listDocuments`, `createGrant`, …) that return typed data;
 *   - a `<domain>Keys` factory: hierarchical query keys (`['documents', 'list', filters]`) so a
 *     mutation can invalidate a whole branch (`documentKeys.lists()`);
 *   - TanStack Query hooks (`useDocuments`, `useDeleteDocument`, …) that wire keys, functions and
 *     cache invalidation together. Components use the hooks only.
 */

/** Options callers may pass to query hooks without touching keys or query functions. */
export interface QueryHookOptions {
  enabled?: boolean;
  staleTime?: number;
  refetchInterval?: number | false;
  refetchOnWindowFocus?: boolean;
}

/** Upload / download progress reported to the UI. `percent` is null when the size is unknown. */
export interface TransferProgress {
  loaded: number;
  total: number | null;
  percent: number | null;
}
