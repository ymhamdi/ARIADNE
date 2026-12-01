import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ProvenanceBadge, SyntheticDataBadge, type ProvenanceOrigin } from '@/components/ui';

const LABELS: [ProvenanceOrigin, string, string][] = [
  ['patient', 'Saisi par le patient', 'Patient'],
  ['document', "Extrait d'un document", 'Document'],
  ['consultation', 'Consultation passée', 'Consultation'],
  ['clinician', 'Professionnel de santé', 'Soignant'],
  ['ai', "Généré par l'IA", 'IA'],
];

describe('ProvenanceBadge', () => {
  it.each(LABELS)('labels the "%s" origin with text and an icon', (origin, label) => {
    const { container } = render(<ProvenanceBadge origin={origin} />);
    const badge = container.querySelector(`[data-origin="${origin}"]`);
    expect(badge).not.toBeNull();
    expect(badge).toHaveTextContent(`Origine : ${label}`);
    expect(badge?.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    expect(screen.getByText('Origine :')).toHaveClass('sr-only');
  });

  it.each(LABELS)('has a short label for "%s"', (origin, _label, short) => {
    render(<ProvenanceBadge origin={origin} compact />);
    expect(screen.getByText(short)).toBeInTheDocument();
  });

  it('marks synthetic data as "Données fictives"', () => {
    render(<SyntheticDataBadge />);
    expect(screen.getByText('Données fictives')).toBeInTheDocument();
  });
});
