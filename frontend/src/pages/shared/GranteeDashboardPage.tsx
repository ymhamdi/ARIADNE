import { Construction } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { EmptyState, PageHeader } from '@/components/ui';

/** Placeholder created by the frontend foundation; the "Frontend care & professional" workstream replaces it. */
export default function GranteeDashboardPage() {
  const { t } = useTranslation();
  return (
    <>
      <PageHeader title={t('nav.sharedPatients')} />
      <EmptyState
        icon={Construction}
        title={t('placeholder.title')}
        description={t('placeholder.description')}
      />
    </>
  );
}
