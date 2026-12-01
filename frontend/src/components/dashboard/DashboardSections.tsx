import {
  ArrowRight,
  Bell,
  CalendarClock,
  ClipboardPlus,
  FileText,
  FileUp,
  Sparkles,
  Stethoscope,
  type LucideIcon,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

import {
  Badge,
  ButtonLink,
  Card,
  CardHeader,
  DateText,
  EmptyState,
  ErrorState,
  parseApiDate,
  ProvenanceBadge,
  SkeletonText,
} from '@/components/ui';
import { useTimeline } from '@/services/api/care';
import { useDocuments } from '@/services/api/documents';
import type { TimelineEvent, TimelineEventType } from '@/types/api';

const QUICK_ACTIONS: { to: string; icon: LucideIcon; label: string; hint: string }[] = [
  {
    to: '/patient/navigator',
    icon: Sparkles,
    label: 'dashboard.actions.navigator',
    hint: 'dashboard.actions.navigatorHint',
  },
  {
    to: '/patient/documents?upload=1',
    icon: FileUp,
    label: 'dashboard.actions.document',
    hint: 'dashboard.actions.documentHint',
  },
  {
    to: '/patient/preparations/new',
    icon: ClipboardPlus,
    label: 'dashboard.actions.preparation',
    hint: 'dashboard.actions.preparationHint',
  },
];

export function QuickActions() {
  const { t } = useTranslation('patient');
  return (
    <nav aria-label={t('dashboard.quickActions')}>
      <ul className="grid gap-3 sm:grid-cols-3">
        {QUICK_ACTIONS.map(({ to, icon: Icon, label, hint }) => (
          <li key={to}>
            <Link
              to={to}
              className="group flex h-full min-h-20 items-center gap-3 rounded-xl border border-brand-100 bg-brand-50 p-4 transition-colors hover:border-brand-200 hover:bg-brand-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
            >
              <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-white">
                <Icon aria-hidden className="size-5" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block font-semibold text-brand-900">{t(label)}</span>
                <span className="block text-sm text-ink-700">{t(hint)}</span>
              </span>
              <ArrowRight
                aria-hidden
                className="size-5 shrink-0 text-brand-700 transition-transform group-hover:translate-x-0.5 rtl:rotate-180"
              />
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

const EVENT_ICONS: Record<TimelineEventType, LucideIcon> = {
  appointment: CalendarClock,
  follow_up: Stethoscope,
  reminder: Bell,
  consultation: Stethoscope,
  document: FileText,
};
const UPCOMING_TYPES: TimelineEventType[] = [
  'appointment',
  'follow_up',
  'reminder',
  'consultation',
];
const UPCOMING_LIMIT = 5;

/** Future appointments, follow-ups, reminders and planned consultations (ascending). */
export function upcomingEvents(
  events: readonly TimelineEvent[],
  now = new Date(),
): TimelineEvent[] {
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);
  return events
    .filter((event) => UPCOMING_TYPES.includes(event.type))
    .filter((event) => {
      const date = parseApiDate(event.date);
      return date !== null && date.getTime() >= startOfToday.getTime();
    })
    .slice(0, UPCOMING_LIMIT);
}

export function UpcomingCard() {
  const { t } = useTranslation('patient');
  const timeline = useTimeline();
  return (
    <Card as="section" aria-labelledby="dashboard-upcoming-title">
      <CardHeader
        titleId="dashboard-upcoming-title"
        title={t('dashboard.upcoming.title')}
        description={t('dashboard.upcoming.description')}
        actions={
          <ButtonLink to="/patient/care" variant="ghost" size="sm" rightIcon={ArrowRight}>
            {t('dashboard.upcoming.seeAll')}
          </ButtonLink>
        }
      />
      <div className="mt-4">
        {timeline.isPending ? (
          <SkeletonText lines={4} />
        ) : timeline.isError ? (
          <ErrorState
            compact
            error={timeline.error}
            onRetry={() => void timeline.refetch()}
            retrying={timeline.isFetching}
          />
        ) : (
          (() => {
            const events = upcomingEvents(timeline.data);
            if (events.length === 0) {
              return (
                <EmptyState compact icon={CalendarClock} title={t('dashboard.upcoming.empty')} />
              );
            }
            return (
              <ul className="flex flex-col divide-y divide-ink-100">
                {events.map((event) => {
                  const Icon = EVENT_ICONS[event.type];
                  return (
                    <li
                      key={`${event.type}-${event.id}`}
                      className="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
                    >
                      <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-ink-100 text-brand-700">
                        <Icon aria-hidden className="size-5" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="font-medium text-ink-900">{event.title}</p>
                        <p className="text-sm text-ink-600">
                          {t(`common:enum.TimelineEventType.${event.type}`)} ·{' '}
                          <DateText
                            value={event.date}
                            format={event.date.length > 10 ? 'datetime' : 'date'}
                          />
                          {event.subtitle ? ` · ${event.subtitle}` : null}
                        </p>
                      </div>
                      {event.origin === 'simulated' ? (
                        <Badge tone="synthetic">{t('dashboard.upcoming.simulated')}</Badge>
                      ) : (
                        <ProvenanceBadge origin={event.origin} compact />
                      )}
                    </li>
                  );
                })}
              </ul>
            );
          })()
        )}
        <p className="mt-4 text-xs text-ink-600">{t('dashboard.upcoming.notBooked')}</p>
      </div>
    </Card>
  );
}

export function RecentDocumentsCard() {
  const { t } = useTranslation('patient');
  const documents = useDocuments();
  return (
    <Card as="section" aria-labelledby="dashboard-documents-title">
      <CardHeader
        titleId="dashboard-documents-title"
        title={t('dashboard.documents.title')}
        actions={
          <ButtonLink to="/patient/documents" variant="ghost" size="sm" rightIcon={ArrowRight}>
            {t('dashboard.documents.seeAll')}
          </ButtonLink>
        }
      />
      <div className="mt-4">
        {documents.isPending ? (
          <SkeletonText lines={3} />
        ) : documents.isError ? (
          <ErrorState
            compact
            error={documents.error}
            onRetry={() => void documents.refetch()}
            retrying={documents.isFetching}
          />
        ) : documents.data.length === 0 ? (
          <EmptyState compact icon={FileText} title={t('dashboard.documents.empty')} />
        ) : (
          <ul className="flex flex-col divide-y divide-ink-100">
            {documents.data.slice(0, 4).map((document) => (
              <li key={document.id} className="py-2.5 first:pt-0 last:pb-0">
                <Link
                  to={`/patient/documents/${document.id}`}
                  className="flex min-h-11 items-center gap-3 rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                >
                  <FileText aria-hidden className="size-5 shrink-0 text-info" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium text-brand-700 hover:underline">
                      {document.title}
                    </span>
                    <span className="block text-sm text-ink-600">
                      {t(`common:enum.DocumentCategory.${document.category}`)} ·{' '}
                      <DateText value={document.document_date ?? document.created_at} />
                    </span>
                  </span>
                  {document.has_ai_summary ? (
                    <Badge tone="ai" icon={Sparkles}>
                      IA
                    </Badge>
                  ) : null}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
