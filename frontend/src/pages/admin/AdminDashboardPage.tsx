import {
  ArrowRight,
  FileText,
  Handshake,
  Hospital,
  ShieldX,
  Stethoscope,
  UserCheck,
  Users,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  AICallsChart,
  AuditActivityChart,
  CentersByVerificationChart,
  UsersByRoleChart,
} from '@/components/admin/AdminCharts';
import {
  Alert,
  ButtonLink,
  DateText,
  ErrorState,
  LoadingState,
  PageHeader,
  StatCard,
} from '@/components/ui';
import { useAdminStats } from '@/services/api/admin';

/** Aggregated platform statistics. Admins never see medical content. */
export default function AdminDashboardPage() {
  const { t } = useTranslation('admin');
  const stats = useAdminStats();

  return (
    <>
      <PageHeader title={t('dashboard.title')} description={t('dashboard.intro')} />
      {stats.isPending ? (
        <LoadingState />
      ) : stats.isError ? (
        <ErrorState
          error={stats.error}
          onRetry={() => void stats.refetch()}
          retrying={stats.isFetching}
        />
      ) : (
        <div className="flex flex-col gap-6">
          {stats.data.doctors_pending_verification > 0 ? (
            <Alert
              variant="warning"
              icon={Stethoscope}
              title={t('dashboard.pendingTitle', {
                count: stats.data.doctors_pending_verification,
              })}
              actions={
                <ButtonLink to="/admin/users?pending=1" rightIcon={ArrowRight} size="sm">
                  {t('dashboard.pendingCta')}
                </ButtonLink>
              }
            >
              {t('dashboard.pendingBody')}
            </Alert>
          ) : null}
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <li>
              <StatCard
                label={t('dashboard.users')}
                value={Object.values(stats.data.users_by_role).reduce((sum, n) => sum + n, 0)}
                icon={Users}
              />
            </li>
            <li>
              <StatCard
                label={t('dashboard.pendingDoctors')}
                value={stats.data.doctors_pending_verification}
                icon={UserCheck}
                tone={stats.data.doctors_pending_verification > 0 ? 'warning' : 'success'}
              />
            </li>
            <li>
              <StatCard
                label={t('dashboard.centers')}
                value={stats.data.centers_total}
                hint={t('dashboard.services', { count: stats.data.services_total })}
                icon={Hospital}
                tone="info"
              />
            </li>
            <li>
              <StatCard
                label={t('dashboard.documents')}
                value={stats.data.documents_total}
                hint={t('dashboard.documentsHint')}
                icon={FileText}
                tone="neutral"
              />
            </li>
            <li>
              <StatCard
                label={t('dashboard.grants')}
                value={stats.data.active_grants}
                icon={Handshake}
                tone="brand"
              />
            </li>
            <li>
              <StatCard
                label={t('dashboard.deniedWeek')}
                value={stats.data.audit_last_7_days.reduce((sum, day) => sum + day.denied, 0)}
                hint={t('dashboard.deniedWeekHint')}
                icon={ShieldX}
                tone="danger"
              />
            </li>
          </ul>
          <div className="grid gap-4 lg:grid-cols-2">
            <UsersByRoleChart stats={stats.data} />
            <CentersByVerificationChart stats={stats.data} />
            <AICallsChart stats={stats.data} />
            <AuditActivityChart stats={stats.data} />
          </div>
          <p className="text-sm text-ink-600">
            {t('dashboard.generatedAt')}{' '}
            <DateText value={stats.data.generated_at} format="datetime" />
            {' · '}
            {t('dashboard.privacy')}
          </p>
        </div>
      )}
    </>
  );
}
