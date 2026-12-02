import { LogOut } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Navigate, Outlet, useLocation } from 'react-router';

import { Button, ErrorState, LoadingState } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { homePathFor } from '@/contexts/roles';
import type { Role } from '@/types/api';

/** Location state set when redirecting to /login: the page to come back to after sign-in. */
export interface LoginRedirectState {
  from?: string;
}

export interface RequireAuthProps {
  /** Allowed roles; omit to accept any signed-in user. */
  roles?: readonly Role[];
  /** Rendered when allowed; defaults to the nested routes (<Outlet />). */
  children?: ReactNode;
}

/**
 * Route guard. Unauthenticated → /login (with `state.from` = current path, except after an
 * explicit logout) · wrong role → that role's home (patient /patient, doctor /doctor,
 * caregiver /caregiver, admin /admin).
 * The server enforces the same rules; this only keeps the UI coherent.
 */
export function RequireAuth({ roles, children }: RequireAuthProps) {
  const { t } = useTranslation();
  const { status, user, sessionError, refreshUser, logout, logoutReason } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <LoadingState fullPage />;

  if (status === 'error') {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-ink-50 p-4">
        <div className="w-full max-w-lg">
          <ErrorState
            error={sessionError}
            title={t('errors.sessionTitle')}
            description={t('errors.sessionDescription')}
            onRetry={() => void refreshUser()}
          />
          <div className="mt-4 flex justify-center">
            <Button
              variant="ghost"
              leftIcon={LogOut}
              onClick={() => void logout({ callServer: false })}
            >
              {t('nav.logout')}
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (status === 'anonymous' || !user) {
    // Return here after sign-in only for a deep link or an expired session. After an explicit
    // logout the next person (often another account on a shared device) must not land on the
    // previous user's page: it would open, and audit, a record they did not ask for.
    const explicitLogout = logoutReason === 'manual' || logoutReason === 'deleted';
    const state: LoginRedirectState | undefined = explicitLogout
      ? undefined
      : { from: `${location.pathname}${location.search}${location.hash}` };
    return <Navigate to="/login" replace state={state} />;
  }

  if (roles && !roles.includes(user.role)) {
    return <Navigate to={homePathFor(user.role)} replace />;
  }

  return children ?? <Outlet />;
}
