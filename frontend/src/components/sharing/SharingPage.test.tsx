import { configure, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it } from 'vitest';

import SharingPage from '@/pages/patient/SharingPage';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { GrantOut } from '@/types/api';

import { installFakeApi } from './fakeApi.testutils';

// Data renders after the fake API answers: allow for a loaded CI machine.
configure({ asyncUtilTimeout: 5000 });

const grant: GrantOut = {
  id: 5,
  patient_id: 1,
  patient_name: 'Patient Test',
  grantee: { id: 3, full_name: 'Dr Karim Test', role: 'doctor', specialty_name: 'Cardiologie' },
  purpose: 'Consultation de suivi',
  documents: [{ id: 11, title: 'Bilan sanguin (fictif)', category: 'lab_result' }],
  preparations: [],
  share_followup: true,
  can_download: false,
  can_add_careplan: true,
  expires_at: null,
  revoked_at: null,
  status: 'active',
  created_at: '2026-11-30T09:00:00+00:00',
  updated_at: '2026-11-30T09:00:00+00:00',
};

let api: ReturnType<typeof installFakeApi>;
afterEach(() => api.restore());

describe('SharingPage — revocation', { timeout: 15_000 }, () => {
  it('asks for confirmation, explains the immediate effect, and revokes only on confirm', async () => {
    api = installFakeApi({
      'GET /sharing/grants': () => [grant],
      'POST /sharing/grants/5/revoke': () => ({
        ...grant,
        status: 'revoked',
        revoked_at: '2026-12-01T10:00:00+00:00',
      }),
    });
    const user = userEvent.setup();
    renderWithProviders(<SharingPage />, {
      route: '/patient/sharing',
      path: '/patient/sharing',
      auth: { user: makeUser() },
    });

    await user.click(await screen.findByRole('button', { name: 'Révoquer' }));
    let dialog = await screen.findByRole('alertdialog');
    expect(within(dialog).getByText(/L'accès prend fin immédiatement/)).toBeInTheDocument();

    // Cancelling keeps the access.
    await user.click(within(dialog).getByRole('button', { name: 'Annuler' }));
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
    expect(api.calls.some((call) => call.url.endsWith('/revoke'))).toBe(false);

    await user.click(screen.getByRole('button', { name: 'Révoquer' }));
    dialog = await screen.findByRole('alertdialog');
    await user.click(within(dialog).getByRole('button', { name: "Révoquer l'accès" }));
    expect(await screen.findByText('Accès de Dr Karim Test révoqué.')).toBeInTheDocument();
    expect(api.calls.filter((call) => call.url === '/sharing/grants/5/revoke')).toHaveLength(1);
  });
});
