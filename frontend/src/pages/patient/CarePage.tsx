import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';

import { AppointmentsTab } from '@/components/care/AppointmentsTab';
import { CarePlansTab } from '@/components/care/CarePlansTab';
import { ConsultationsTab } from '@/components/care/ConsultationsTab';
import { RemindersTab } from '@/components/care/RemindersTab';
import { TimelineTab } from '@/components/care/TimelineTab';
import { PageHeader, Tabs } from '@/components/ui';

const TABS = ['timeline', 'consultations', 'plan', 'appointments', 'reminders'] as const;
type CareTab = (typeof TABS)[number];

function isCareTab(value: string | null): value is CareTab {
  return value !== null && (TABS as readonly string[]).includes(value);
}

/** Patient care continuity: timeline, consultations, follow-up plan, appointments, reminders. */
export default function CarePage() {
  const { t } = useTranslation('care');
  const [searchParams, setSearchParams] = useSearchParams();
  const requested = searchParams.get('tab');
  const tab: CareTab = isCareTab(requested) ? requested : 'timeline';

  return (
    <>
      <PageHeader title={t('title')} description={t('intro')} />
      <Tabs
        label={t('tabsLabel')}
        value={tab}
        onValueChange={(id) => setSearchParams({ tab: id }, { replace: true })}
        items={[
          { id: 'timeline', label: t('tabs.timeline'), content: <TimelineTab /> },
          { id: 'consultations', label: t('tabs.consultations'), content: <ConsultationsTab /> },
          { id: 'plan', label: t('tabs.plan'), content: <CarePlansTab /> },
          { id: 'appointments', label: t('tabs.appointments'), content: <AppointmentsTab /> },
          { id: 'reminders', label: t('tabs.reminders'), content: <RemindersTab /> },
        ]}
      />
    </>
  );
}
