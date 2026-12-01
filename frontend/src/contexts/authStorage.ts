/**
 * Session token storage. The JWT lives in sessionStorage (cleared when the browser session
 * ends — docs/ARCHITECTURE.md §9). Production hardening (httpOnly cookie + refresh rotation) is
 * documented but not implemented.
 */
const TOKEN_KEY = 'wassel.auth.token';
const EXPIRES_AT_KEY = 'wassel.auth.expiresAt';

/** Fired on `window` when an authenticated request gets a 401 (expired or revoked session). */
export const AUTH_UNAUTHORIZED_EVENT = 'wassel:auth-unauthorized';

function storage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

/** Expiry timestamp (ms since epoch) of the stored token, or null. */
export function getTokenExpiresAt(): number | null {
  const raw = storage()?.getItem(EXPIRES_AT_KEY);
  const value = raw ? Number(raw) : NaN;
  return Number.isFinite(value) ? value : null;
}

/** The stored token if it has not expired yet (an expired token is removed). */
export function getStoredToken(): string | null {
  const store = storage();
  const token = store?.getItem(TOKEN_KEY) ?? null;
  if (!token) return null;
  const expiresAt = getTokenExpiresAt();
  if (expiresAt !== null && expiresAt <= Date.now()) {
    clearStoredToken();
    return null;
  }
  return token;
}

export function storeToken(token: string, expiresInSeconds: number): void {
  const store = storage();
  if (!store) return;
  store.setItem(TOKEN_KEY, token);
  store.setItem(EXPIRES_AT_KEY, String(Date.now() + Math.max(0, expiresInSeconds) * 1000));
}

export function clearStoredToken(): void {
  const store = storage();
  store?.removeItem(TOKEN_KEY);
  store?.removeItem(EXPIRES_AT_KEY);
}

export function emitUnauthorized(): void {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(AUTH_UNAUTHORIZED_EVENT));
}
