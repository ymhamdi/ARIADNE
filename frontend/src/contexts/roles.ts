import type { Role } from '@/types/api';

/** Landing route of each role (RequireAuth sends a user with the wrong role here). */
export const ROLE_HOME: Record<Role, string> = {
  patient: '/patient',
  doctor: '/doctor',
  caregiver: '/caregiver',
  admin: '/admin',
};

export function homePathFor(role: Role): string {
  return ROLE_HOME[role];
}

/** Paths that must never be used as a post-login destination. */
const AUTH_PATHS = ['/login', '/register'];

/**
 * Validates a "return to" path: internal only (no protocol-relative or absolute URL), not an auth
 * page. Returns null when unsafe.
 */
export function safeReturnPath(path: unknown): string | null {
  if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) return null;
  if (path.includes('\\')) return null;
  const pathname = path.split(/[?#]/)[0] ?? '';
  if (AUTH_PATHS.includes(pathname)) return null;
  return path;
}
