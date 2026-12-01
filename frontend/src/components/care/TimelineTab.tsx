import {
  Bell,
  CalendarClock,
  ClipboardList,
  FileText,
  History,
  Stethoscope,
  type LucideIcon,
} from 'lucide-react';
import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';

import { Badge, DateText, EmptyState, ErrorState, LoadingState } from '@/components/ui';
import { useTimeline } from '@/services/api/care';
import type { TimelineEvent, TimelineEventType } from '@/types/api';

import { isPast } from './careUtils';
import { OriginBadge } from './OriginBadge';

const ICONS: Record<TimelineEventType, LucideIcon> = {
  consultation: Stethoscope,
  follow_up: ClipboardList,
  appointment: CalendarClock,
  reminder: Bell,
  document: FileText,
};

/** Events stored as a calendar day (follow-up date, document date): no time is shown. */
const DAY_LEVEL: ReadonlySet<TimelineEventType> = new Set(['follow_up', 'document']);

/** i18n enum used to label the `status` of each event type. */
const STATUS_ENUM: Partial<Record<TimelineEventType, string>> = {
  consultation: 'ConsultationStatus',
  follow_up: 'CarePlanStatus',
  appointment: 'AppointmentStatus',
};

function TimelineList({ events }: { events: TimelineEvent[] }) {
  const { t } = useTranslation('care');
  return (
    <ol className="relative flex flex-col gap-3 border-s-2 border-brand-100 ps-5">
      {events.map((event) => {
        const Icon = ICONS[event.type];
        const statusEnum = STATUS_ENUM[event.type];
        const status = event.status
          ? statusEnum
            ? t(`common:enum.${statusEnum}.${event.status}`)
            : t(`timeline.status.${event.status}`, { defaultValue: event.status })
          : null;
        return (
          <li key={`${event.type}-${event.id}`} className="relative">
            <span
              aria-hidden
              className="absolute -start-[33px] top-3 flex size-6 items-center justify-center rounded-full border-2 border-white bg-brand-600 text-white"
            >
              <Icon className="size-3.5" />
            </span>
            <article className="rounded-xl border border-ink-200 bg-white p-4 shadow-card">
              <div className="flex flex-wrap items-center gap-2 text-sm text-ink-600">
                <span className="font-medium text-brand-700">
                  {t(`common:enum.TimelineEventType.${event.type}`)}
                </span>
                <span aria-hidden>·</span>
                <DateText
                  value={event.date}
                  format={DAY_LEVEL.has(event.type) ? 'date' : 'datetime'}
                />
              </div>
              <h4 className="mt-1 font-semibold text-ink-900">{event.title}</h4>
              {event.subtitle ? <p className="text-sm text-ink-600">{event.subtitle}</p> : null}
              <div className="mt-2 flex flex-wrap gap-2">
                <OriginBadge origin={event.origin} />
                {status ? <Badge tone="neutral">{status}</Badge> : null}
              </div>
            </article>
          </li>
        );
      })}
    </ol>
  );
}

/** GET /care/timeline split into "À venir" (soonest first) and "Passé" (most recent first). */
export function TimelineTab() {
  const { t } = useTranslation('care');
  const timeline = useTimeline();

  const { upcoming, past } = useMemo(() => {
    const events = timeline.data ?? [];
    return {
      upcoming: events.filter((event) => !isPast(event.date)),
      past: events.filter((event) => isPast(event.date)).reverse(),
    };
  }, [timeline.data]);

  if (timeline.isPending) return <LoadingState label={t('timeline.loading')} />;
  if (timeline.isError) {
    return (
      <ErrorState
        error={timeline.error}
        onRetry={() => void timeline.refetch()}
        retrying={timeline.isFetching}
      />
    );
  }
  if (timeline.data.length === 0) {
    return (
      <EmptyState
        icon={History}
        title={t('timeline.empty')}
        description={t('timeline.emptyHint')}
      />
    );
  }
  return (
    <div className="flex flex-col gap-8">
      <p className="text-sm text-ink-600">{t('timeline.legend')}</p>
      <section aria-labelledby="timeline-upcoming">
        <h3 id="timeline-upcoming" className="mb-3 text-lg font-semibold text-ink-900">
          {t('timeline.upcoming')}{' '}
          <span className="text-sm font-normal text-ink-600">({upcoming.length})</span>
        </h3>
        {upcoming.length === 0 ? (
          <p className="text-sm text-ink-600">{t('timeline.noUpcoming')}</p>
        ) : (
          <TimelineList events={upcoming} />
        )}
      </section>
      <section aria-labelledby="timeline-past">
        <h3 id="timeline-past" className="mb-3 text-lg font-semibold text-ink-900">
          {t('timeline.past')}{' '}
          <span className="text-sm font-normal text-ink-600">({past.length})</span>
        </h3>
        {past.length === 0 ? (
          <p className="text-sm text-ink-600">{t('timeline.noPast')}</p>
        ) : (
          <TimelineList events={past} />
        )}
      </section>
    </div>
  );
}
