import { Navigate, Outlet, useLocation } from 'react-router';

import { LoadingState } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { safeReturnPath } from '@/contexts/roles';

import type { LoginRedirectState } from './RequireAuth';

/** Post-login destination: the saved return path when safe, otherwise the role's home. */
export function useAfterLoginPath(): (homePath: string) => string {
  const location = useLocation();
  const state = location.state as LoginRedirectState | null;
  return (homePath: string) => safeReturnPath(state?.from) ?? homePath;
}

/** Wraps /login and /register: a signed-in user is sent to their space instead. */
export function GuestOnly() {
  const { status, homePath } = useAuth();
  const afterLogin = useAfterLoginPath();
  if (status === 'loading') return <LoadingState fullPage />;
  if (status === 'authenticated') return <Navigate to={afterLogin(homePath)} replace />;
  return <Outlet />;
}
