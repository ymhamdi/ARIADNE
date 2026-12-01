import { configure, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { installFakeApi } from '@/components/sharing/fakeApi.testutils';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { CenterOut } from '@/types/api';

import { CenterFormModal } from './CenterFormModal';

// Data renders after the fake API answers: allow for a loaded CI machine.
configure({ asyncUtilTimeout: 5000 });

const center: CenterOut = {
  id: 4,
  name: 'Centre de démonstration (fictif)',
  center_type: 'primary_care_center',
  governorate: 'Tunis',
  city: 'Tunis',
  address: null,
  phone: null,
  email: null,
  latitude: 36.8,
  longitude: 10.18,
  coordinates_are_approximate: true,
  languages: ['ar', 'fr'],
  wheelchair_accessible: null,
  public_transport_accessible: true,
  public_transport_info: null,
  parking_available: null,
  opening_hours: null,
  cnam_convention: false,
  cost_info: null,
  source: 'Données fictives de démonstration',
  source_url: null,
  verification_status: 'synthetic_demo',
  verified_at: null,
  verification_note: null,
  is_active: true,
  services: [],
  created_at: '2026-11-01T09:00:00+00:00',
  updated_at: '2026-11-01T09:00:00+00:00',
};

let api: ReturnType<typeof installFakeApi>;
afterEach(() => api.restore());

const governorates = () => [{ name: 'Tunis', name_ar: 'تونس', latitude: 36.8, longitude: 10.18 }];

describe('CenterFormModal', { timeout: 15_000 }, () => {
  it('requires name, type, governorate, city and source before creating a centre', async () => {
    api = installFakeApi({ 'GET /directory/governorates': governorates });
    const user = userEvent.setup();
    renderWithProviders(<CenterFormModal center={null} onClose={vi.fn()} />, {
      auth: { user: makeUser({ role: 'admin' }) },
    });

    await user.click(screen.getByRole('button', { name: 'Enregistrer' }));
    expect(await screen.findByText('Saisissez le nom (2 caractères minimum).')).toBeInTheDocument();
    expect(screen.getByText("Choisissez le type d'établissement.")).toBeInTheDocument();
    expect(screen.getByText('Choisissez le gouvernorat.')).toBeInTheDocument();
    expect(screen.getByText('Indiquez la ville.')).toBeInTheDocument();
    expect(
      screen.getByText('Indiquez la source de ces informations (3 caractères minimum).'),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/Nom de l'établissement/)).toHaveAttribute('aria-invalid', 'true');
    expect(api.calls.some((call) => call.method === 'POST')).toBe(false);
  });

  it('sends a full replacement on edit, with languages, verification status and is_active', async () => {
    api = installFakeApi({
      'GET /directory/governorates': governorates,
      'PUT /admin/centers/4': () => center,
    });
    const onClose = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<CenterFormModal center={center} onClose={onClose} />, {
      auth: { user: makeUser({ role: 'admin' }) },
    });
    // Unknown attributes stay unknown ("Information non disponible"), never "Non".
    expect(screen.getByLabelText('Accès en fauteuil roulant')).toHaveValue('');
    await screen.findByRole('option', { name: 'Tunis' });

    await user.click(screen.getByRole('button', { name: 'Enregistrer' }));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    const put = api.calls.find((call) => call.method === 'PUT');
    expect(put?.data).toMatchObject({
      name: center.name,
      languages: ['ar', 'fr'],
      verification_status: 'synthetic_demo',
      is_active: true,
      wheelchair_accessible: null,
      public_transport_accessible: true,
      cnam_convention: false,
    });
  });
});
