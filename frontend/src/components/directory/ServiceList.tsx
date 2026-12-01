import { CalendarCheck, Clock, MonitorSmartphone } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge, cn, formatDate } from '@/components/ui';
import type { ServiceOut } from '@/types/api';

import { TriStateValue } from './TriStateValue';

export interface ServiceListProps {
  services: readonly ServiceOut[];
  /** Services listed first (e.g. the services that matched a navigator search). */
  highlightIds?: readonly number[];
  /** Maximum number of services shown; the rest is summarised ("+ 2 autres services"). */
  limit?: number;
  /** Full details (description, telemedicine, appointment) for the detail panel. */
  detailed?: boolean;
  className?: string;
}

/** Availability is "verified" only when `availability_verified_at` is set (CLAUDE.md rule 2). */
export function ServiceAvailability({ service }: { service: ServiceOut }) {
  const { t, i18n } = useTranslation('directory');
  const verifiedAt = service.availability_verified_at;
  return (
    <div className="flex flex-col gap-0.5 text-sm">
      {service.availability_info ? (
        <p className="text-ink-700">{service.availability_info}</p>
      ) : null}
      {verifiedAt ? (
        <p className="inline-flex items-center gap-1 text-success-700">
          <CalendarCheck aria-hidden className="size-4 shrink-0" />
          {t('center.availabilityVerified', {
            date: formatDate(verifiedAt, 'date', i18n.language),
          })}
        </p>
      ) : (
        <p className="inline-flex items-start gap-1 font-medium text-warning-700">
          <Clock aria-hidden className="mt-0.5 size-4 shrink-0" />
          {t('center.availabilityNotVerified')}
        </p>
      )}
    </div>
  );
}

export function ServiceList({
  services,
  highlightIds = [],
  limit,
  detailed = false,
  className,
}: ServiceListProps) {
  const { t } = useTranslation('directory');
  const active = services.filter((service) => service.is_active);
  if (active.length === 0) {
    return <p className={cn('text-sm text-ink-600', className)}>{t('center.noServices')}</p>;
  }
  const highlighted = new Set(highlightIds);
  const ordered = [
    ...active.filter((service) => highlighted.has(service.id)),
    ...active.filter((service) => !highlighted.has(service.id)),
  ];
  const shown = limit ? ordered.slice(0, limit) : ordered;
  const hidden = ordered.length - shown.length;

  return (
    <div className={className}>
      <ul className="flex flex-col divide-y divide-ink-100 rounded-lg border border-ink-200">
        {shown.map((service) => (
          <li
            key={service.id}
            className={cn(
              'flex flex-col gap-1.5 px-3 py-2.5',
              highlighted.has(service.id) && 'bg-brand-50/60',
            )}
          >
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <span className="font-medium text-ink-900">{service.name}</span>
              <Badge tone="neutral">{service.specialty_name}</Badge>
              <Badge tone="neutral">{t(`common:enum.ServiceType.${service.service_type}`)}</Badge>
              {!detailed && service.telemedicine_available === true ? (
                <Badge tone="info" icon={MonitorSmartphone}>
                  {t('center.telemedicine')}
                </Badge>
              ) : null}
            </div>
            {detailed && service.description ? (
              <p className="text-sm text-ink-700">{service.description}</p>
            ) : null}
            {detailed ? (
              <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
                <div className="flex flex-wrap gap-x-1.5">
                  <dt className="text-ink-600">{t('center.telemedicine')} :</dt>
                  <dd>
                    <TriStateValue value={service.telemedicine_available} />
                  </dd>
                </div>
                <div className="flex flex-wrap gap-x-1.5">
                  <dt className="text-ink-600">{t('center.appointmentRequired')} :</dt>
                  <dd>
                    <TriStateValue value={service.appointment_required} />
                  </dd>
                </div>
              </dl>
            ) : null}
            <ServiceAvailability service={service} />
          </li>
        ))}
      </ul>
      {hidden > 0 ? (
        <p className="mt-1.5 text-sm text-ink-600">{t('center.moreServices', { count: hidden })}</p>
      ) : null}
    </div>
  );
}
