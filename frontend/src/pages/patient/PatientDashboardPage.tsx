import { ClipboardCheck, FileText, Share2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

import {
  QuickActions,
  RecentDocumentsCard,
  UpcomingCard,
} from '@/components/dashboard/DashboardSections';
import { AIStatusIndicator, Card, PageHeader, StatCard } from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { useDocuments } from '@/services/api/documents';
import { usePreparations } from '@/services/api/preparations';
import { useGrants } from '@/services/api/sharing';

export default function PatientDashboardPage() {
  const { t } = useTranslation('patient');
  const user = useCurrentUser();
  const documents = useDocuments();
  const preparations = usePreparations();
  const grants = useGrants({ status: 'active' });
  const firstName = user.full_name.split(' ')[0] ?? user.full_name;
  const unavailable = t('dashboard.stats.unavailable');
  const count = (query: { isPending: boolean; isError: boolean }, value: number | undefined) =>
    query.isPending ? '…' : query.isError || value === undefined ? unavailable : value;

  return (
    <>
      <PageHeader
        title={t('dashboard.greeting', { name: firstName })}
        documentTitle={t('dashboard.title')}
        description={t('dashboard.intro')}
        actions={<AIStatusIndicator />}
      />
      <div className="flex flex-col gap-6">
        <QuickActions />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Link
            to="/patient/documents"
            className="rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <StatCard
              label={t('dashboard.stats.documents')}
              value={count(documents, documents.data?.length)}
              icon={FileText}
              tone="info"
            />
          </Link>
          <Link
            to="/patient/preparations"
            className="rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <StatCard
              label={t('dashboard.stats.preparations')}
              value={count(
                preparations,
                preparations.data?.filter((preparation) => preparation.status === 'ready').length,
              )}
              hint={
                preparations.data
                  ? t('dashboard.stats.preparationsHint', { count: preparations.data.length })
                  : undefined
              }
              icon={ClipboardCheck}
              tone="success"
            />
          </Link>
          <Link
            to="/patient/sharing"
            className="rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
          >
            <StatCard
              label={t('dashboard.stats.shares')}
              value={count(grants, grants.data?.length)}
              hint={t('dashboard.stats.sharesHint')}
              icon={Share2}
              tone="brand"
            />
          </Link>
        </div>

        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <UpcomingCard />
          </div>
          <div className="flex flex-col gap-6 lg:col-span-2">
            <RecentDocumentsCard />
            <Card tone="muted" padding="sm" className="sm:p-5">
              <h2 className="text-base font-semibold text-ink-900">{t('dashboard.ai.title')}</h2>
              <p className="mt-1 text-sm text-ink-700">{t('dashboard.ai.description')}</p>
            </Card>
          </div>
        </div>
      </div>
    </>
  );
}
