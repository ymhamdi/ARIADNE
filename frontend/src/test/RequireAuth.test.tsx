import { screen } from '@testing-library/react';
import { useLocation, type RouteObject } from 'react-router';
import { describe, expect, it } from 'vitest';

import { RequireAuth, type LoginRedirectState } from '@/components/layout/RequireAuth';
import type { AuthContextValue } from '@/contexts/AuthContext';

import { makeUser } from './fixtures';
import { renderWithProviders } from './utils';

function LoginProbe() {
  const location = useLocation();
  const state = location.state as LoginRedirectState | null;
  return <p>Page de connexion (retour : {state?.from ?? 'aucun'})</p>;
}

const routes: RouteObject[] = [
  { path: '/login', element: <LoginProbe /> },
  {
    element: <RequireAuth roles={['patient']} />,
    children: [{ path: '/patient/documents', element: <p>Documents du patient</p> }],
  },
  { path: '/doctor', element: <p>Accueil médecin</p> },
];

function renderAt(route: string, auth: Partial<AuthContextValue>) {
  return renderWithProviders(<></>, { routes, route, auth });
}

describe('RequireAuth', () => {
  it('sends an anonymous visitor to /login with the return path', async () => {
    const { router } = renderAt('/patient/documents?tri=date', { status: 'anonymous' });
    expect(
      await screen.findByText('Page de connexion (retour : /patient/documents?tri=date)'),
    ).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
  });

  it('keeps the return path after an expired session', async () => {
    renderAt('/patient/documents', { status: 'anonymous', logoutReason: 'expired' });
    expect(
      await screen.findByText('Page de connexion (retour : /patient/documents)'),
    ).toBeInTheDocument();
  });

  it('drops the return path after an explicit logout (next account starts at its home)', async () => {
    const { router } = renderAt('/patient/documents', {
      status: 'anonymous',
      logoutReason: 'manual',
    });
    expect(await screen.findByText('Page de connexion (retour : aucun)')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
  });

  it("sends a signed-in user with the wrong role to that role's home", async () => {
    const { router } = renderAt('/patient/documents', { user: makeUser({ role: 'doctor' }) });
    expect(await screen.findByText('Accueil médecin')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/doctor');
  });

  it('renders the protected page for the right role', async () => {
    renderAt('/patient/documents', { user: makeUser({ role: 'patient' }) });
    expect(await screen.findByText('Documents du patient')).toBeInTheDocument();
  });

  it('shows a loading state while the session is being checked', async () => {
    renderAt('/patient/documents', { status: 'loading' });
    expect(await screen.findByRole('status')).toHaveTextContent('Chargement…');
    expect(screen.queryByText('Documents du patient')).not.toBeInTheDocument();
  });
});
