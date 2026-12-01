import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { AuthContextValue } from '@/contexts/AuthContext';
import LoginPage from '@/pages/auth/LoginPage';
import { ApiError } from '@/services/http';

import { makeUser } from './fixtures';
import { renderWithProviders } from './utils';

function renderLogin(login: AuthContextValue['login']) {
  return renderWithProviders(<></>, {
    route: '/login',
    routes: [
      { path: '/login', element: <LoginPage /> },
      { path: '*', element: <p>Espace après connexion</p> },
    ],
    auth: { login },
  });
}

const submitButton = () => screen.getByRole('button', { name: 'Se connecter' });

describe('LoginPage', () => {
  it('shows French validation messages linked to the fields', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => makeUser());
    renderLogin(login);

    await user.click(submitButton());

    expect(await screen.findByText('Saisissez votre adresse e-mail.')).toBeInTheDocument();
    expect(screen.getByText('Saisissez votre mot de passe.')).toBeInTheDocument();
    const email = screen.getByLabelText(/Adresse e-mail/);
    expect(email).toHaveAttribute('aria-invalid', 'true');
    expect(email).toHaveAccessibleDescription('Saisissez votre adresse e-mail.');

    await user.type(email, 'pas-une-adresse');
    await user.click(submitButton());
    expect(await screen.findByText(/Saisissez une adresse e-mail valide/)).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });

  it('submits trimmed credentials to login()', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => makeUser());
    const { router } = renderLogin(login);

    await user.type(screen.getByLabelText(/Adresse e-mail/), '  patient.demo@example.com ');
    await user.type(screen.getByLabelText(/Mot de passe/), 'MotDePasse2026');
    await user.click(submitButton());

    expect(await screen.findByText('Espace après connexion')).toBeInTheDocument();
    expect(login).toHaveBeenCalledWith({
      email: 'patient.demo@example.com',
      password: 'MotDePasse2026',
    });
    expect(router.state.location.pathname).toBe('/patient');
  });

  it('shows the server message when the sign-in is refused', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => {
      throw new ApiError({
        status: 401,
        code: 'invalid_credentials',
        message: 'Adresse e-mail ou mot de passe incorrect.',
      });
    });
    renderLogin(login);

    await user.type(screen.getByLabelText(/Adresse e-mail/), 'patient.demo@example.com');
    await user.type(screen.getByLabelText(/Mot de passe/), 'MauvaisMotDePasse1');
    await user.click(submitButton());

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Adresse e-mail ou mot de passe incorrect.',
    );
  });
});
