import { configure, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { makeUser } from '@/test/fixtures';
import { renderWithProviders } from '@/test/utils';
import type { DocumentOut, GrantOut, PreparationOut } from '@/types/api';

import { FakeHttpError, installFakeApi } from './fakeApi.testutils';
import { GrantFormModal } from './GrantFormModal';

// Data renders after the fake API answers: allow for a loaded CI machine.
configure({ asyncUtilTimeout: 5000 });

const document: DocumentOut = {
  id: 11,
  patient_id: 1,
  title: 'Bilan sanguin (fictif)',
  category: 'lab_result',
  document_date: '2026-10-02',
  notes: null,
  original_filename: 'bilan.pdf',
  mime_type: 'application/pdf',
  size_bytes: 2048,
  sha256: 'x',
  text_source: 'pdf_text',
  ocr_status: 'not_needed',
  has_text: true,
  consultation_id: null,
  has_ai_summary: false,
  created_at: '2026-10-02T09:00:00+00:00',
  updated_at: '2026-10-02T09:00:00+00:00',
};

function preparation(id: number, status: PreparationOut['status'], title: string): PreparationOut {
  return {
    id,
    patient_id: 1,
    title,
    appointment_id: null,
    status,
    inputs: {
      symptoms: [],
      questions: [],
      info_to_share: [],
      document_ids: [],
      consultation_ids: [],
    },
    ai_draft: null,
    content: null,
    ai: null,
    validation: null,
    generated_at: null,
    created_at: '2026-10-02T09:00:00+00:00',
    updated_at: '2026-10-02T09:00:00+00:00',
  };
}

const created: GrantOut = {
  id: 7,
  patient_id: 1,
  patient_name: 'Patient Test',
  grantee: { id: 9, full_name: 'Aidant Test', role: 'caregiver', specialty_name: null },
  purpose: null,
  documents: [{ id: 11, title: 'Bilan sanguin (fictif)', category: 'lab_result' }],
  preparations: [],
  share_followup: false,
  can_download: false,
  can_add_careplan: false,
  expires_at: null,
  revoked_at: null,
  status: 'active',
  created_at: '2026-11-30T09:00:00+00:00',
  updated_at: '2026-11-30T09:00:00+00:00',
};

let api: ReturnType<typeof installFakeApi>;
afterEach(() => api.restore());

describe('GrantFormModal', { timeout: 15_000 }, () => {
  it('validates the grantee and the shared items, then sends the confirmed consent', async () => {
    api = installFakeApi({
      'GET /documents': () => [document],
      'GET /preparations': () => [
        preparation(21, 'ready', 'Préparation prête'),
        preparation(22, 'draft', 'Préparation brouillon'),
      ],
      'POST /sharing/grants': () => created,
    });
    const onClose = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<GrantFormModal grant={null} onClose={onClose} />, {
      auth: { user: makeUser() },
    });
    const review = () => screen.getByRole('button', { name: 'Vérifier le partage' });

    // Nothing chosen: a verified doctor and at least one item are required.
    await user.click(review());
    expect(
      await screen.findByText('Choisissez un médecin vérifié dans la liste.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/Sélectionnez au moins un élément à partager/)).toBeInTheDocument();

    // Only READY preparations are offered.
    expect(await screen.findByLabelText('Préparation prête')).toBeInTheDocument();
    expect(screen.queryByLabelText('Préparation brouillon')).not.toBeInTheDocument();

    // Caregiver: e-mail validated; no "care plan" permission for a caregiver.
    await user.click(screen.getByLabelText(/Un proche aidant/));
    expect(screen.queryByText("Autoriser l'ajout de consignes de suivi")).not.toBeInTheDocument();
    const email = screen.getByLabelText(/Adresse e-mail de l'aidant/);
    await user.type(email, 'pas-un-email');
    await user.click(review());
    expect(await screen.findByText("Cette adresse e-mail n'est pas valide.")).toBeInTheDocument();

    await user.clear(email);
    await user.type(email, 'aidant.test@example.com');
    await user.click(screen.getByLabelText('Bilan sanguin (fictif)'));
    await user.click(review());

    // Summary before confirmation; nothing sent yet.
    expect(await screen.findByText('Personne autorisée')).toBeInTheDocument();
    expect(screen.getByText(/aidant\.test@example\.com · Aidant/)).toBeInTheDocument();
    expect(api.calls.some((call) => call.method === 'POST')).toBe(false);

    await user.click(screen.getByRole('button', { name: 'Confirmer le partage' }));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    const post = api.calls.find((call) => call.method === 'POST');
    expect(post?.data).toEqual({
      grantee_id: null,
      grantee_email: 'aidant.test@example.com',
      document_ids: [11],
      preparation_ids: [],
      share_followup: false,
      can_download: false,
      can_add_careplan: false,
      expires_at: null,
      purpose: null,
    });
  }, 20_000);

  it('shows the server refusal (e.g. an active grant already exists) and stays on the form', async () => {
    api = installFakeApi({
      'GET /documents': () => [document],
      'GET /preparations': () => [],
      'POST /sharing/grants': () => {
        throw new FakeHttpError(
          409,
          'grant_already_active',
          'Un accès actif existe déjà pour cette personne : modifiez-le ou révoquez-le.',
        );
      },
    });
    const user = userEvent.setup();
    renderWithProviders(<GrantFormModal grant={null} onClose={vi.fn()} />, {
      auth: { user: makeUser() },
    });
    await user.click(screen.getByLabelText(/Un proche aidant/));
    await user.type(screen.getByLabelText(/Adresse e-mail de l'aidant/), 'aidant.test@example.com');
    await user.click(screen.getByRole('switch', { name: /Partager mon suivi/ }));
    await user.click(screen.getByRole('button', { name: 'Vérifier le partage' }));
    await user.click(await screen.findByRole('button', { name: 'Confirmer le partage' }));
    expect(await screen.findByText(/Un accès actif existe déjà/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Vérifier le partage' })).toBeVisible();
  });
});
