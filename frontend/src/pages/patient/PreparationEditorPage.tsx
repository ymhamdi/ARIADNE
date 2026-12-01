import { Construction } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { EmptyState, PageHeader } from '@/components/ui';

/** Placeholder created by the frontend foundation; the "Frontend patient" workstream replaces it. */
export default function PreparationEditorPage() {
  const { t } = useTranslation();
  return (
    <>
      <PageHeader title={t('nav.preparations')} />
      <EmptyState
        icon={Construction}
        title={t('placeholder.title')}
        description={t('placeholder.description')}
      />
    </>
  );
}
