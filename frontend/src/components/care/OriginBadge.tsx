import { FlaskConical } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge, ProvenanceBadge } from '@/components/ui';

export type CareOrigin = 'patient' | 'clinician' | 'simulated';

/**
 * Provenance of a care item: written by the patient (teal), by a clinician (green) or simulated
 * demo data (amber dashed). Same colours as everywhere else in the app.
 */
export function OriginBadge({ origin, mine = false }: { origin: CareOrigin; mine?: boolean }) {
  const { t } = useTranslation('care');
  if (origin === 'simulated') {
    return (
      <Badge tone="synthetic" icon={FlaskConical} title={t('origin.simulatedHint')}>
        {t('origin.simulated')}
      </Badge>
    );
  }
  if (origin === 'clinician') return <ProvenanceBadge origin="clinician" />;
  return <ProvenanceBadge origin="patient" label={mine ? t('origin.mine') : undefined} />;
}
