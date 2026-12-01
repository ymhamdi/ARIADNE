import type { LoginIn, RegisterIn, TokenOut, UserOut } from '@/types/api';

import { http } from '../http';

/**
 * Session endpoints. The current user is cached under `authKeys.me()` and exposed by
 * `useAuth()` (src/contexts/AuthContext.tsx) — use that hook instead of querying /auth/me again.
 */
export const authKeys = {
  all: ['auth'] as const,
  me: () => [...authKeys.all, 'me'] as const,
};

export async function login(input: LoginIn): Promise<TokenOut> {
  const { data } = await http.post<TokenOut>('/auth/login', input);
  return data;
}

export async function register(input: RegisterIn): Promise<TokenOut> {
  const { data } = await http.post<TokenOut>('/auth/register', input);
  return data;
}

/** Stateless on the server (audit entry only). */
export async function logout(): Promise<void> {
  await http.post('/auth/logout', undefined, { skipUnauthorizedEvent: true });
}

export async function getMe(): Promise<UserOut> {
  const { data } = await http.get<UserOut>('/auth/me');
  return data;
}
