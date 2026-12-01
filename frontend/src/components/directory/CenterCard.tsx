import { MapPin, Phone } from 'lucide-react';
import { useId, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Card, cn, VerificationBadge } from '@/components/ui';
import type { CenterOut } from '@/types/api';

import { ServiceList } from './ServiceList';
import { TriStateValue } from './TriStateValue';

export interface CenterCardProps {
  center: CenterOut;
  /** Services shown first (navigator: the services that matched). */
  highlightServiceIds?: readonly number[];
  /** Badges or facts shown under the title (distance, "hors du lieu demandé"…). */
  meta?: ReactNode;
  /** Extra content between the header and the services (match reasons…). */
  children?: ReactNode;
  actions?: ReactNode;
  headingLevel?: 'h2' | 'h3';
  selected?: boolean;
  serviceLimit?: number;
  id?: string;
  className?: string;
}

/** One directory entry: identity, verification/synthetic badge, services, contact and access. */
export function CenterCard({
  center,
  highlightServiceIds,
  meta,
  children,
  actions,
  headingLevel: Heading = 'h3',
  selected = false,
  serviceLimit = 3,
  id,
  className,
}: CenterCardProps) {
  const { t } = useTranslation('directory');
  const titleId = useId();

  return (
    <Card
      as="article"
      padding="none"
      id={id}
      tabIndex={id ? -1 : undefined}
      aria-labelledby={titleId}
      className={cn(
        'scroll-mt-24 transition-shadow outline-none',
        selected && 'ring-2 ring-brand-600 ring-offset-2',
        className,
      )}
    >
      <div className="flex flex-col gap-4 p-4 sm:p-5">
        <header className="flex flex-col gap-2">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0 flex-1">
              <Heading id={titleId} className="text-base font-semibold text-ink-900 sm:text-lg">
                {center.name}
              </Heading>
              <p className="text-sm text-ink-600">
                {t(`common:enum.CenterType.${center.center_type}`)} ·{' '}
                {t('center.location', { city: center.city, governorate: center.governorate })}
              </p>
            </div>
            <VerificationBadge
              kind="center"
              status={center.verification_status}
              verifiedAt={center.verified_at}
            />
          </div>
          {meta ? <div className="flex flex-wrap items-center gap-2">{meta}</div> : null}
        </header>

        {children}

        <section aria-label={t('center.services')}>
          <ServiceList
            services={center.services}
            highlightIds={highlightServiceIds}
            limit={serviceLimit}
          />
        </section>

        <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex items-start gap-2 sm:col-span-2">
            <dt className="sr-only">{t('center.address')}</dt>
            <MapPin aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-500" />
            <dd className="text-ink-700">
              {center.address ?? (
                <span className="text-ink-600 italic">{t('common:ui.notAvailable')}</span>
              )}
            </dd>
          </div>
          {center.phone ? (
            <div className="flex items-center gap-2 sm:col-span-2">
              <dt className="sr-only">{t('center.phone')}</dt>
              <Phone aria-hidden className="size-4 shrink-0 text-ink-500" />
              <dd>
                <a
                  href={`tel:${center.phone.replace(/\s+/g, '')}`}
                  className="inline-flex min-h-11 items-center font-medium text-brand-700 underline underline-offset-2 hover:text-brand-900"
                  aria-label={t('center.call', { phone: center.phone })}
                >
                  {center.phone}
                </a>
              </dd>
            </div>
          ) : null}
          <AttributeRow label={t('center.wheelchair')}>
            <TriStateValue value={center.wheelchair_accessible} />
          </AttributeRow>
          <AttributeRow label={t('center.publicTransport')}>
            <TriStateValue value={center.public_transport_accessible} />
          </AttributeRow>
          <AttributeRow label={t('center.cnam')}>
            <TriStateValue value={center.cnam_convention} />
          </AttributeRow>
          <AttributeRow label={t('center.languages')}>
            {center.languages.length > 0 ? (
              center.languages.map((code) => t(`common:enum.Language.${code}`)).join(', ')
            ) : (
              <span className="text-ink-600 italic">{t('common:ui.notAvailable')}</span>
            )}
          </AttributeRow>
        </dl>

        {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
      </div>
    </Card>
  );
}

function AttributeRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-1.5">
      <dt className="text-ink-600">{label} :</dt>
      <dd className="text-ink-900">{children}</dd>
    </div>
  );
}
