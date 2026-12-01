import { configure, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import { FakeHttpError, installFakeApi } from '@/components/sharing/fakeApi.testutils';
import GranteeDashboardPage from '@/pages/shared/GranteeDashboardPage';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { SharedPatientSummary } from '@/types/api';

// Data renders after the fake API answers: allow for a loaded CI machine.
configure({ asyncUtilTimeout: 5000 });

let api: ReturnType<typeof installFakeApi>;
afterEach(() => api.restore());

const summary: SharedPatientSummary = {
  patient_id: 1,
  full_name: 'Salma Test',
  birth_year: 1988,
  document_count: 2,
  preparation_count: 1,
  grant: {
    id: 5,
    patient_id: 1,
    patient_name: 'Salma Test',
    grantee: { id: 3, full_name: 'Dr Karim Test', role: 'doctor', specialty_name: 'Cardiologie' },
    purpose: null,
    documents: [],
    preparations: [],
    share_followup: true,
    can_download: false,
    can_add_careplan: true,
    expires_at: '2027-01-31T22:59:59+00:00',
    revoked_at: null,
    status: 'active',
    created_at: '2026-11-30T09:00:00+00:00',
    updated_at: '2026-11-30T09:00:00+00:00',
  },
};

describe('GranteeDashboardPage', { timeout: 15_000 }, () => {
  it('shows the pending-verification banner instead of an error for an unverified doctor', async () => {
    api = installFakeApi({
      'GET /shared/patients': () => {
        throw new FakeHttpError(
          403,
          'doctor_not_verified',
          'Votre compte médecin doit être vérifié par un administrateur.',
        );
      },
    });
    renderWithProviders(<GranteeDashboardPage />, {
      auth: { user: makeUser({ id: 3, role: 'doctor', full_name: 'Dr Pending Test' }) },
    });

    expect(
      await screen.findByText('Compte en attente de vérification par un administrateur'),
    ).toBeInTheDocument();
    await waitFor(() =>
      expect(api.calls.some((call) => call.url === '/shared/patients')).toBe(true),
    );
    expect(screen.queryByText('Une erreur est survenue')).not.toBeInTheDocument();
    expect(api.calls.some((call) => call.url === '/shared/access-history')).toBe(false);
  });

  it('lists the patients who shared with a verified doctor, without the banner', async () => {
    api = installFakeApi({
      'GET /shared/patients': () => [summary],
      'GET /shared/access-history': () => [],
    });
    const verified = makeUser({ id: 3, role: 'doctor', full_name: 'Dr Karim Test' });
    renderWithProviders(<GranteeDashboardPage />, {
      auth: {
        user: {
          ...verified,
          doctor_profile: verified.doctor_profile && {
            ...verified.doctor_profile,
            verification_status: 'verified',
          },
        },
      },
    });

    expect(await screen.findByText('Salma Test')).toBeInTheDocument();
    expect(screen.getByText('Né(e) en 1988')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ouvrir le dossier partagé' })).toHaveAttribute(
      'href',
      '/shared/patients/1',
    );
    expect(
      screen.queryByText('Compte en attente de vérification par un administrateur'),
    ).not.toBeInTheDocument();
  });
});
