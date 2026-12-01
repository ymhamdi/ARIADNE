import { ClipboardList, Plus, Share2, Sparkles } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

import {
  Alert,
  Badge,
  ButtonLink,
  DateText,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Table,
} from '@/components/ui';
import { usePreparations } from '@/services/api/preparations';

export default function PreparationsPage() {
  const { t } = useTranslation('preparations');
  const preparations = usePreparations();
  const newButton = (
    <ButtonLink to="/patient/preparations/new" leftIcon={Plus}>
      {t('new')}
    </ButtonLink>
  );

  return (
    <>
      <PageHeader title={t('title')} description={t('description')} actions={newButton} />
      <Alert variant="info" icon={Share2} className="mb-5">
        {t('shareInfo')}
      </Alert>
      {preparations.isPending ? (
        <LoadingState />
      ) : preparations.isError ? (
        <ErrorState
          error={preparations.error}
          onRetry={() => void preparations.refetch()}
          retrying={preparations.isFetching}
        />
      ) : preparations.data.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title={t('list.emptyTitle')}
          description={t('list.emptyDescription')}
          action={newButton}
        />
      ) : (
        <Table
          caption={t('list.caption')}
          rows={preparations.data}
          getRowKey={(preparation) => preparation.id}
          columns={[
            {
              key: 'title',
              header: t('list.titleCol'),
              primary: true,
              cell: (preparation) => (
                <Link
                  to={`/patient/preparations/${preparation.id}`}
                  className="font-medium text-brand-700 underline-offset-2 hover:underline"
                >
                  {preparation.title}
                </Link>
              ),
            },
            {
              key: 'status',
              header: t('list.status'),
              cell: (preparation) => (
                <Badge tone={preparation.status === 'ready' ? 'success' : 'neutral'}>
                  {t(`common:enum.PreparationStatus.${preparation.status}`)}
                </Badge>
              ),
            },
            {
              key: 'ai',
              header: t('list.ai'),
              cell: (preparation) =>
                preparation.ai_draft ? (
                  <Badge tone="ai" icon={Sparkles}>
                    {t('list.aiOrganised')}
                  </Badge>
                ) : (
                  <span className="text-ink-600">{t('list.notOrganised')}</span>
                ),
            },
            {
              key: 'updated',
              header: t('list.updated'),
              cell: (preparation) => <DateText value={preparation.updated_at} format="datetime" />,
            },
          ]}
        />
      )}
    </>
  );
}
