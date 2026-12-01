import { ArrowRight, ClockAlert, History, ShieldX, Users } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AuditEventList } from '@/components/sharing/AuditEventList';
import { useAuditText } from '@/components/sharing/auditText';
import {
  Alert,
  Badge,
  Button,
  ButtonLink,
  Card,
  CardHeader,
  DateText,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  VerificationBadge,
} from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { useAccessHistory, useSharedPatients } from '@/services/api/shared';
import { isApiError } from '@/services/http';
import type { AuditLogOut, SharedPatientSummary } from '@/types/api';

const HISTORY_PREVIEW = 15;

function PatientCard({ patient, isDoctor }: { patient: SharedPatientSummary; isDoctor: boolean }) {
  const { t } = useTranslation('shared');
  const { grant } = patient;
  const shared = [
    t('dashboard.documents', { count: patient.document_count }),
    t('dashboard.preparations', { count: patient.preparation_count }),
    grant.share_followup ? t('dashboard.followupShared') : null,
  ].filter(Boolean);
  return (
    <article
      className="flex h-full flex-col rounded-xl border border-ink-200 bg-white p-4 shadow-card sm:p-5"
      aria-labelledby={`patient-${patient.patient_id}`}
    >
      <h3 id={`patient-${patient.patient_id}`} className="text-lg font-semibold text-ink-900">
        {patient.full_name}
      </h3>
      <p className="text-sm text-ink-600">
        {patient.birth_year
          ? t('dashboard.birthYear', { year: patient.birth_year })
          : t('dashboard.birthYearUnknown')}
      </p>
      {grant.purpose ? (
        <p className="mt-2 text-sm text-ink-800">
          <span className="font-medium">{t('dashboard.purpose')} :</span> {grant.purpose}
        </p>
      ) : null}
      <p className="mt-2 text-sm text-ink-800">
        <span className="font-medium">{t('dashboard.shared')} :</span> {shared.join(' · ')}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {grant.can_download ? <Badge tone="brand">{t('dashboard.canDownload')}</Badge> : null}
        {isDoctor && grant.can_add_careplan ? (
          <Badge tone="success">{t('dashboard.canAddCareplan')}</Badge>
        ) : null}
        <Badge tone={grant.expires_at ? 'warning' : 'neutral'}>
          {grant.expires_at ? (
            <>
              {t('dashboard.expires')} <DateText value={grant.expires_at} format="date" />
            </>
          ) : (
            t('dashboard.noExpiry')
          )}
        </Badge>
      </div>
      <div className="mt-auto pt-4">
        <ButtonLink
          to={`/shared/patients/${patient.patient_id}`}
          rightIcon={ArrowRight}
          variant="secondary"
          fullWidth
        >
          {t('dashboard.open')}
        </ButtonLink>
      </div>
    </article>
  );
}

function AccessHistory({ patientNames }: { patientNames: Map<number, string> }) {
  const { t } = useTranslation('shared');
  const me = useCurrentUser();
  const history = useAccessHistory();
  const { resourceLabel } = useAuditText();
  const [showAll, setShowAll] = useState(false);
  const resourceName = (log: AuditLogOut) => {
    const name = log.patient_id !== null ? patientNames.get(log.patient_id) : undefined;
    const resource = resourceLabel(log);
    return [
      resource,
      name ?? (log.patient_id !== null ? t('history.patientId', { id: log.patient_id }) : null),
    ]
      .filter(Boolean)
      .join(' · ');
  };

  if (history.isPending) return <LoadingState />;
  if (history.isError) {
    return (
      <ErrorState
        error={history.error}
        onRetry={() => void history.refetch()}
        retrying={history.isFetching}
      />
    );
  }
  if (history.data.length === 0) {
    return <EmptyState compact icon={History} title={t('history.empty')} />;
  }
  const events = showAll ? history.data : history.data.slice(0, HISTORY_PREVIEW);
  return (
    <div className="flex flex-col gap-3">
      <AuditEventList
        events={events}
        meId={me.id}
        resourceName={resourceName}
        label={t('history.title')}
      />
      {history.data.length > HISTORY_PREVIEW ? (
        <Button variant="ghost" onClick={() => setShowAll((value) => !value)}>
          {showAll ? t('history.showLess') : t('history.showAll', { count: history.data.length })}
        </Button>
      ) : null}
    </div>
  );
}

/** Doctor / caregiver home: patients who shared with me, and my own access history. */
export default function GranteeDashboardPage() {
  const { t } = useTranslation('shared');
  const user = useCurrentUser();
  const isDoctor = user.role === 'doctor';
  const verification = user.doctor_profile?.verification_status ?? 'pending';
  const patients = useSharedPatients();
  const notVerified =
    (isApiError(patients.error) && patients.error.code === 'doctor_not_verified') ||
    (isDoctor && verification !== 'verified' && !patients.isSuccess);
  const patientNames = useMemo(
    () => new Map((patients.data ?? []).map((p) => [p.patient_id, p.full_name])),
    [patients.data],
  );

  return (
    <>
      <PageHeader
        title={t(isDoctor ? 'dashboard.titleDoctor' : 'dashboard.titleCaregiver')}
        description={t(isDoctor ? 'dashboard.introDoctor' : 'dashboard.introCaregiver')}
        actions={
          isDoctor ? <VerificationBadge kind="doctor" status={verification} size="md" /> : null
        }
      />
      <div className="flex flex-col gap-6">
        {notVerified ? (
          <Alert
            variant={verification === 'rejected' ? 'danger' : 'warning'}
            icon={verification === 'rejected' ? ShieldX : ClockAlert}
            title={t(verification === 'rejected' ? 'unverified.rejectedTitle' : 'unverified.title')}
          >
            {t(verification === 'rejected' ? 'unverified.rejectedBody' : 'unverified.body')}
          </Alert>
        ) : null}

        <section aria-labelledby="shared-patients-title" className="flex flex-col gap-3">
          <h2 id="shared-patients-title" className="text-xl font-semibold text-ink-900">
            {t('dashboard.patientsTitle')}
          </h2>
          {notVerified ? (
            <p className="text-sm text-ink-600">{t('unverified.noPatients')}</p>
          ) : patients.isPending ? (
            <LoadingState />
          ) : patients.isError ? (
            <ErrorState
              error={patients.error}
              onRetry={() => void patients.refetch()}
              retrying={patients.isFetching}
            />
          ) : patients.data.length === 0 ? (
            <EmptyState
              icon={Users}
              title={t('dashboard.empty')}
              description={t(
                isDoctor ? 'dashboard.emptyHintDoctor' : 'dashboard.emptyHintCaregiver',
              )}
            />
          ) : (
            <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {patients.data.map((patient) => (
                <li key={patient.patient_id}>
                  <PatientCard patient={patient} isDoctor={isDoctor} />
                </li>
              ))}
            </ul>
          )}
        </section>

        {notVerified ? null : (
          <Card as="section" aria-labelledby="history-title">
            <CardHeader
              titleId="history-title"
              title={t('history.title')}
              description={t('history.intro')}
            />
            <AccessHistory patientNames={patientNames} />
          </Card>
        )}
      </div>
    </>
  );
}
