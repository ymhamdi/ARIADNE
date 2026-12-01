import { CalendarClock, ClipboardList, EyeOff, Stethoscope } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { CarePlanItem } from '@/components/care/CarePlanItem';
import { doctorName } from '@/components/care/careUtils';
import { OriginBadge } from '@/components/care/OriginBadge';
import { useSpecialtyName } from '@/components/care/useSpecialtyName';
import {
  Badge,
  DateText,
  EmptyState,
  ErrorState,
  LoadingState,
  SyntheticDataBadge,
} from '@/components/ui';
import { useSharedFollowUp } from '@/services/api/shared';
import { isApiError } from '@/services/http';

function Section({
  title,
  icon: Icon,
  count,
  empty,
  children,
}: {
  title: string;
  icon: typeof Stethoscope;
  count: number;
  empty: string;
  children: ReactNode;
}) {
  return (
    <section className="flex flex-col gap-3">
      <h3 className="flex items-center gap-2 text-lg font-semibold text-ink-900">
        <Icon aria-hidden className="size-5 text-brand-700" />
        {title} <span className="text-sm font-normal text-ink-600">({count})</span>
      </h3>
      {count === 0 ? <p className="text-sm text-ink-600">{empty}</p> : children}
    </section>
  );
}

/** Follow-up shared by the patient (only when the grant has `share_followup`). Read-only. */
export function SharedFollowUp({ patientId, shared }: { patientId: number; shared: boolean }) {
  const { t } = useTranslation('shared');
  const specialtyName = useSpecialtyName();
  const followup = useSharedFollowUp(patientId, { enabled: shared });

  if (!shared) {
    return (
      <EmptyState
        icon={EyeOff}
        title={t('followup.notShared')}
        description={t('followup.notSharedHint')}
      />
    );
  }
  if (followup.isPending) return <LoadingState />;
  if (followup.isError) {
    if (isApiError(followup.error) && followup.error.code === 'followup_not_shared') {
      return (
        <EmptyState
          icon={EyeOff}
          title={t('followup.notShared')}
          description={t('followup.notSharedHint')}
        />
      );
    }
    return (
      <ErrorState
        error={followup.error}
        onRetry={() => void followup.refetch()}
        retrying={followup.isFetching}
      />
    );
  }
  const { consultations, care_plans: carePlans, appointments } = followup.data;
  return (
    <div className="flex flex-col gap-8">
      <Section
        title={t('followup.carePlans')}
        icon={ClipboardList}
        count={carePlans.length}
        empty={t('followup.noCarePlans')}
      >
        <ul className="flex flex-col gap-3">
          {carePlans.map((plan) => (
            <li key={plan.id}>
              <CarePlanItem plan={plan} viewer="grantee" />
            </li>
          ))}
        </ul>
      </Section>
      <Section
        title={t('followup.consultations')}
        icon={Stethoscope}
        count={consultations.length}
        empty={t('followup.noConsultations')}
      >
        <ul className="flex flex-col gap-3">
          {consultations.map((c) => (
            <li key={c.id} className="rounded-xl border border-ink-200 bg-white p-4 shadow-card">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm text-ink-600">
                    <DateText value={c.consulted_at} format="datetime" />
                  </p>
                  <h4 className="font-semibold text-ink-900">
                    {c.provider_name ?? (doctorName(c.doctor_name) || t('followup.consultation'))}
                  </h4>
                  <p className="text-sm text-ink-600">
                    {[specialtyName(c.specialty_code), c.center_name].filter(Boolean).join(' · ')}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <OriginBadge origin={c.source === 'clinician' ? 'clinician' : 'patient'} />
                  {c.is_simulated ? <SyntheticDataBadge /> : null}
                  <Badge tone="neutral">{t(`common:enum.ConsultationStatus.${c.status}`)}</Badge>
                </div>
              </div>
              {c.reason ? (
                <p className="mt-2 text-sm text-ink-800">
                  <span className="font-medium">{t('followup.reason')} :</span> {c.reason}
                </p>
              ) : null}
              {c.outcome_summary ? (
                <p className="mt-1 text-sm text-ink-800">
                  <span className="font-medium">{t('followup.outcome')} :</span> {c.outcome_summary}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      </Section>
      <Section
        title={t('followup.appointments')}
        icon={CalendarClock}
        count={appointments.length}
        empty={t('followup.noAppointments')}
      >
        <p className="text-sm text-ink-600">{t('followup.appointmentsNotice')}</p>
        <ul className="flex flex-col gap-2">
          {appointments.map((a) => (
            <li
              key={a.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-ink-200 bg-white p-4"
            >
              <div>
                <p className="font-semibold text-ink-900">
                  <DateText value={a.scheduled_at} format="datetime" />
                </p>
                <p className="text-sm text-ink-600">
                  {[a.provider_name, a.center_name, specialtyName(a.specialty_code)]
                    .filter(Boolean)
                    .join(' · ')}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <OriginBadge origin={a.kind === 'simulated_demo' ? 'simulated' : 'patient'} />
                <Badge tone="neutral">{t(`common:enum.AppointmentStatus.${a.status}`)}</Badge>
              </div>
            </li>
          ))}
        </ul>
      </Section>
    </div>
  );
}
