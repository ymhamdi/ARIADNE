import { configure, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { renderWithProviders } from '@/test/utils';
import type { DocumentOut, PreparationContent, PreparationOut } from '@/types/api';

import { contentFromInputs } from './prepContent';
import { PreparationReview } from './PreparationReview';

// userEvent typing is slow on loaded machines: generous timeouts keep these flows deterministic.
configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 30_000 });

const content: PreparationContent = {
  summary: 'Consultation de suivi.',
  reason: {
    id: 'r1',
    text: 'Suivi de tension',
    origin: 'patient',
    refs: ['R'],
    quote: null,
    edited: false,
  },
  symptoms: [
    {
      id: 's1',
      text: 'Maux de tête le matin',
      origin: 'patient',
      refs: ['S1'],
      quote: null,
      edited: false,
    },
  ],
  history: [
    {
      id: 'h1',
      text: 'Le bilan mentionne un taux de cholestérol',
      origin: 'document',
      refs: ['D12'],
      quote: 'cholestérol total : 2,1 g/L',
      edited: false,
    },
    {
      id: 'h2',
      text: 'Consultation de septembre',
      origin: 'consultation',
      refs: ['C3'],
      quote: null,
      edited: false,
    },
  ],
  questions: [
    {
      id: 'q1',
      text: 'Faut-il refaire un bilan ?',
      origin: 'ai',
      refs: ['Q1'],
      quote: null,
      edited: true,
    },
  ],
  to_communicate: [],
  gaps: [],
};

const preparation: PreparationOut = {
  id: 5,
  patient_id: 1,
  title: 'Consultation de cardiologie',
  appointment_id: null,
  status: 'draft',
  inputs: {
    reason: 'Suivi de tension',
    symptoms: [{ text: 'Maux de tête le matin' }],
    questions: ['Faut-il refaire un bilan ?'],
    info_to_share: [],
    document_ids: [12],
    consultation_ids: [3],
  },
  ai_draft: content,
  content,
  ai: { model: 'llama3.1:8b', prompt_version: 'prep-v1', latency_ms: 5400 },
  validation: {
    items_total: 7,
    items_rejected: 2,
    warnings: ['Un élément citait un document inconnu.'],
  },
  generated_at: '2026-11-30T10:00:00+00:00',
  created_at: '2026-11-30T09:00:00+00:00',
  updated_at: '2026-11-30T10:00:00+00:00',
};

const documents = [{ id: 12, title: 'Bilan lipidique', category: 'lab_result' }] as DocumentOut[];

function renderReview(onDraftChange = vi.fn()) {
  renderWithProviders(
    <PreparationReview
      preparation={preparation}
      draft={content}
      onDraftChange={onDraftChange}
      dirty={false}
      onSave={vi.fn()}
      onReset={vi.fn()}
      saving={false}
      onStatusChange={vi.fn()}
      statusPending={false}
      documents={documents}
      consultations={[]}
    />,
  );
  return onDraftChange;
}

function itemContaining(text: string): HTMLElement {
  const item = screen.getByText(text).closest('li');
  if (!item) throw new Error(`No item for ${text}`);
  return item;
}

describe('PreparationReview', () => {
  it('shows the provenance badge, quote and references of every item', () => {
    renderReview();
    expect(itemContaining('Suivi de tension')).toHaveTextContent('Origine : Saisi par le patient');
    expect(itemContaining('Maux de tête le matin')).toHaveTextContent('Sources : symptôme 1');

    const documentItem = itemContaining('Le bilan mentionne un taux de cholestérol');
    expect(documentItem).toHaveTextContent("Origine : Extrait d'un document");
    expect(documentItem).toHaveTextContent('« cholestérol total : 2,1 g/L »');
    expect(documentItem).toHaveTextContent('Sources : document « Bilan lipidique »');

    expect(itemContaining('Consultation de septembre')).toHaveTextContent(
      'Origine : Consultation passée',
    );
    const aiItem = itemContaining('Faut-il refaire un bilan ?');
    expect(aiItem).toHaveTextContent("Origine : Généré par l'IA");
    expect(aiItem).toHaveTextContent('Modifié');

    expect(
      screen.getByText(/7 élément\(s\) proposé\(s\) par l'IA, 2 rejeté\(s\)/),
    ).toBeInTheDocument();
    expect(screen.getByText('Un élément citait un document inconnu.')).toBeInTheDocument();
    expect(screen.getByText(/pas un avis médical/)).toBeInTheDocument();
  });

  it('marks an edited item (keeping its origin) and adds new items as patient-entered', async () => {
    const user = userEvent.setup();
    const onDraftChange = renderReview();

    const symptom = itemContaining('Maux de tête le matin');
    await user.click(within(symptom).getByRole('button', { name: 'Modifier' }));
    const field = within(symptom).getByRole('textbox');
    await user.clear(field);
    await user.type(field, 'Migraine');
    await user.click(within(symptom).getByRole('button', { name: 'Valider' }));
    expect(onDraftChange).toHaveBeenLastCalledWith(
      expect.objectContaining({
        symptoms: [
          expect.objectContaining({
            id: 's1',
            origin: 'patient',
            refs: ['S1'],
            text: 'Migraine',
            edited: true,
          }),
        ],
      }),
    );

    const section = screen.getByRole('region', { name: 'À communiquer au médecin' });
    await user.type(within(section).getByRole('textbox'), 'Allergie');
    await user.click(within(section).getByRole('button', { name: 'Ajouter un élément' }));
    expect(onDraftChange).toHaveBeenLastCalledWith(
      expect.objectContaining({
        to_communicate: [
          expect.objectContaining({
            text: 'Allergie',
            origin: 'patient',
            refs: [],
            quote: null,
          }),
        ],
      }),
    );
  }, 20_000);
});

describe('contentFromInputs (organisation without AI)', () => {
  it('keeps every input as a patient item and never reuses reserved ids', () => {
    const result = contentFromInputs(
      preparation.inputs,
      documents,
      [],
      {
        symptom: (symptom) => symptom.text,
        document: (document) => `Document : ${document.title}`,
        consultation: () => 'Consultation',
      },
      new Set(['m1']),
    );
    expect(result.reason).toMatchObject({ id: 'm2', origin: 'patient', text: 'Suivi de tension' });
    expect(result.history).toEqual([
      expect.objectContaining({ text: 'Document : Bilan lipidique', origin: 'patient' }),
    ]);
    expect(
      [result.reason, ...result.symptoms, ...result.history, ...result.questions].every(
        (item) => item?.origin === 'patient' && item.refs.length === 0,
      ),
    ).toBe(true);
  });
});
