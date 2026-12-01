import { configure, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it } from 'vitest';

import { FakeHttpError, installFakeApi } from '@/components/sharing/fakeApi.testutils';
import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { CarePlanOut } from '@/types/api';

import { CarePlansTab } from './CarePlansTab';

// Data renders after the fake API answers: allow for a loaded CI machine.
configure({ asyncUtilTimeout: 5000 });

function plan(overrides: Partial<CarePlanOut>): CarePlanOut {
  return {
    id: 1,
    patient_id: 1,
    consultation_id: null,
    author_id: 3,
    author_name: 'Karim Test',
    author_role: 'doctor',
    title: 'Contrôle tensionnel',
    instructions: 'Mesurer la tension chaque matin pendant une semaine.',
    follow_up_date: '2027-01-15',
    status: 'active',
    created_at: '2026-11-20T09:00:00+00:00',
    updated_at: '2026-11-20T09:00:00+00:00',
    ...overrides,
  };
}

let api: ReturnType<typeof installFakeApi>;
afterEach(() => api.restore());

describe('CarePlansTab — clinician instructions are read-only', { timeout: 15_000 }, () => {
  it('labels the clinician, offers only the status, and keeps edit / delete for own notes', async () => {
    api = installFakeApi({
      'GET /care-plans': () => [
        plan({}),
        plan({
          id: 2,
          author_id: 1,
          author_name: 'Patient Test',
          author_role: 'patient',
          title: 'Marcher 30 minutes',
        }),
      ],
      'PATCH /care-plans/1': () => {
        throw new FakeHttpError(403, 'clinician_item_readonly', 'Élément en lecture seule.');
      },
    });
    const user = userEvent.setup();
    renderWithProviders(<CarePlansTab />, { auth: { user: makeUser() } });

    const clinicianCard = (
      await screen.findByText('Consigne du clinicien — Dr Karim Test')
    ).closest('article');
    expect(clinicianCard).not.toBeNull();
    const clinician = within(clinicianCard as HTMLElement);
    expect(clinician.getByText('Professionnel de santé')).toBeInTheDocument();
    expect(clinician.queryByRole('button', { name: 'Modifier' })).not.toBeInTheDocument();
    expect(clinician.queryByRole('button', { name: 'Supprimer' })).not.toBeInTheDocument();
    expect(
      clinician.getByText(/vous pouvez seulement indiquer où vous en êtes/),
    ).toBeInTheDocument();

    const own = within(screen.getByText('Marcher 30 minutes').closest('article') as HTMLElement);
    expect(own.getAllByText('Noté par moi').length).toBeGreaterThan(0);
    expect(own.getByRole('button', { name: 'Modifier' })).toBeInTheDocument();
    expect(own.getByRole('button', { name: 'Supprimer' })).toBeInTheDocument();

    // A refused change is explained in plain French.
    await user.selectOptions(clinician.getByLabelText('Statut'), 'completed');
    expect(
      await screen.findByText(
        /rédigée par un professionnel de santé : vous pouvez seulement en changer le statut/,
      ),
    ).toBeInTheDocument();
  });
});
