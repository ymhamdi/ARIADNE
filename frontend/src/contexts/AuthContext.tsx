/**
 * Authentication state for the whole app.
 *
 *   const { status, user, login, logout, hasRole } = useAuth();
 *   const user = useCurrentUser(); // inside pages protected by <RequireAuth> (never null there)
 *
 * The JWT lives in sessionStorage (authStorage.ts); the current user is the TanStack Query cache
 * entry `authKeys.me()` (GET /api/auth/me), so `useUpdateMe()` refreshes it everywhere. Any 401
 * on an authenticated request, or the token's expiry, ends the session (`logoutReason =
 * 'expired'`) and RequireAuth then redirects to /login with the return path. Logging out clears
 * the whole query cache so no medical data stays in memory for the next user of the browser.
 */
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import { hasStoredLanguage, isSupportedLanguage, setLanguage } from '@/i18n';
import * as authApi from '@/services/api/auth';
import { authKeys } from '@/services/api/auth';
import type { ApiError } from '@/services/http';
import type { LoginIn, RegisterIn, Role, TokenOut, UserOut } from '@/types/api';

import {
  AUTH_UNAUTHORIZED_EVENT,
  clearStoredToken,
  getStoredToken,
  getTokenExpiresAt,
  storeToken,
} from './authStorage';
import { homePathFor } from './roles';

/** `error` = a token exists but /auth/me could not be checked (server unreachable). */
export type AuthStatus = 'loading' | 'authenticated' | 'anonymous' | 'error';
export type LogoutReason = 'manual' | 'expired' | 'deleted';

export interface LogoutOptions {
  reason?: LogoutReason;
  /** Calls POST /auth/logout first (audit entry). Default true; false after account deletion. */
  callServer?: boolean;
}

export interface AuthContextValue {
  status: AuthStatus;
  user: UserOut | null;
  /** Why the last session ended (login page message); reset by a successful login. */
  logoutReason: LogoutReason | null;
  /** Failure of the session check when `status === 'error'`. */
  sessionError: ApiError | null;
  login: (input: LoginIn) => Promise<UserOut>;
  register: (input: RegisterIn) => Promise<UserOut>;
  logout: (options?: LogoutOptions) => Promise<void>;
  /** Re-checks the session (GET /auth/me). */
  refreshUser: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
  /** Home route of the signed-in user, "/" when anonymous. */
  homePath: string;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

const MAX_TIMEOUT_MS = 2_147_483_647;

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [logoutReason, setLogoutReason] = useState<LogoutReason | null>(null);
  const tokenRef = useRef(token);
  tokenRef.current = token;

  const meQuery = useQuery({
    queryKey: authKeys.me(),
    queryFn: authApi.getMe,
    enabled: token !== null,
    staleTime: 5 * 60_000,
  });

  const endSession = useCallback(
    (reason: LogoutReason) => {
      clearStoredToken();
      setToken(null);
      setLogoutReason(reason);
      queryClient.clear();
    },
    [queryClient],
  );

  const startSession = useCallback(
    (out: TokenOut): UserOut => {
      queryClient.clear();
      storeToken(out.access_token, out.expires_in);
      queryClient.setQueryData(authKeys.me(), out.user);
      setToken(out.access_token);
      setLogoutReason(null);
      const preferred = out.user.preferred_language;
      if (!hasStoredLanguage() && isSupportedLanguage(preferred)) {
        void setLanguage(preferred, { persist: false });
      }
      return out.user;
    },
    [queryClient],
  );

  // A 401 on an authenticated request = expired or invalidated session.
  useEffect(() => {
    const onUnauthorized = () => {
      if (tokenRef.current !== null) endSession('expired');
    };
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
  }, [endSession]);

  // End the session when the token expires, even without any request.
  useEffect(() => {
    if (token === null) return undefined;
    const expiresAt = getTokenExpiresAt();
    if (expiresAt === null) return undefined;
    const timer = window.setTimeout(
      () => endSession('expired'),
      Math.min(Math.max(0, expiresAt - Date.now()), MAX_TIMEOUT_MS),
    );
    return () => window.clearTimeout(timer);
  }, [token, endSession]);

  const login = useCallback(
    async (input: LoginIn) => startSession(await authApi.login(input)),
    [startSession],
  );

  const register = useCallback(
    async (input: RegisterIn) => startSession(await authApi.register(input)),
    [startSession],
  );

  const logout = useCallback(
    async ({ reason = 'manual', callServer = true }: LogoutOptions = {}) => {
      if (callServer && tokenRef.current !== null) {
        try {
          await authApi.logout();
        } catch {
          // The server revokes every token of this account (token_version bump, audited), so
          // other tabs/devices get a 401 and show "session expired". If the call fails, the
          // local session still ends here.
        }
      }
      endSession(reason);
    },
    [endSession],
  );

  const { refetch } = meQuery;
  const refreshUser = useCallback(async () => {
    await refetch();
  }, [refetch]);

  const user = token !== null ? (meQuery.data ?? null) : null;
  let status: AuthStatus = 'loading';
  if (token === null) status = 'anonymous';
  else if (user) status = 'authenticated';
  else if (meQuery.isError) status = 'error';

  const sessionError = status === 'error' ? meQuery.error : null;

  const hasRole = useCallback(
    (...roles: Role[]) => user !== null && roles.includes(user.role),
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      logoutReason,
      sessionError,
      login,
      register,
      logout,
      refreshUser,
      hasRole,
      homePath: user ? homePathFor(user.role) : '/',
    }),
    [status, user, logoutReason, sessionError, login, register, logout, refreshUser, hasRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth() must be used inside <AuthProvider>.');
  return context;
}

/** The signed-in user. Only for components rendered under <RequireAuth>. */
export function useCurrentUser(): UserOut {
  const { user } = useAuth();
  if (!user) throw new Error('useCurrentUser() requires an authenticated user (<RequireAuth>).');
  return user;
}
