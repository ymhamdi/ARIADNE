import { ExternalLink } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Alert, formatDate, SyntheticDataBadge, VerificationBadge } from '@/components/ui';
import type { CenterOut } from '@/types/api';

import { ServiceList } from './ServiceList';
import { TextOrUnknown, TriStateValue } from './TriStateValue';

/** Full directory entry with its provenance (source, verification) — used in the detail drawer. */
export function CenterDetail({ center }: { center: CenterOut }) {
  const { t, i18n } = useTranslation('directory');
  const synthetic = center.verification_status === 'synthetic_demo';

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <p className="text-lg font-semibold text-ink-900">{center.name}</p>
        <p className="text-sm text-ink-600">
          {t(`common:enum.CenterType.${center.center_type}`)} ·{' '}
          {t('center.location', { city: center.city, governorate: center.governorate })}
        </p>
        <div className="flex flex-wrap gap-2">
          <VerificationBadge
            kind="center"
            status={center.verification_status}
            verifiedAt={center.verified_at}
          />
        </div>
      </div>

      {synthetic ? (
        <Alert variant="warning" title={<SyntheticDataBadge />}>
          {t('detail.syntheticExplanation')}
        </Alert>
      ) : null}

      <DetailSection title={t('detail.provenance')}>
        <Row label={t('detail.source')}>
          <span>{center.source}</span>
          {center.source_url ? (
            <a
              href={center.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="ms-2 inline-flex items-center gap-1 font-medium text-brand-700 underline underline-offset-2"
            >
              {t('detail.sourceLink')}
              <ExternalLink aria-hidden className="size-3.5" />
            </a>
          ) : null}
        </Row>
        <Row label={t('detail.verification')}>
          {t(`common:enum.CenterVerification.${center.verification_status}`)}
          {' — '}
          {center.verified_at
            ? t('detail.verifiedAt', {
                date: formatDate(center.verified_at, 'date', i18n.language),
              })
            : t('detail.notVerifiedYet')}
        </Row>
        {center.verification_note ? (
          <Row label={t('detail.verificationNote')}>{center.verification_note}</Row>
        ) : null}
        <p className="text-xs text-ink-600">
          {t('detail.updatedAt', { date: formatDate(center.updated_at, 'date', i18n.language) })}
        </p>
      </DetailSection>

      <DetailSection title={t('detail.contact')}>
        <Row label={t('center.address')}>
          <TextOrUnknown value={center.address} />
        </Row>
        <Row label={t('center.phone')}>
          {center.phone ? (
            <a
              href={`tel:${center.phone.replace(/\s+/g, '')}`}
              className="font-medium text-brand-700 underline underline-offset-2"
            >
              {center.phone}
            </a>
          ) : (
            <TextOrUnknown value={null} />
          )}
        </Row>
        <Row label={t('center.email')}>
          {center.email ? (
            <a
              href={`mailto:${center.email}`}
              className="font-medium break-all text-brand-700 underline underline-offset-2"
            >
              {center.email}
            </a>
          ) : (
            <TextOrUnknown value={null} />
          )}
        </Row>
        <Row label={t('center.openingHours')}>
          <TextOrUnknown value={center.opening_hours} />
        </Row>
        <Row label={t('map.title')}>
          {center.latitude === null || center.longitude === null
            ? t('center.noCoordinates')
            : center.coordinates_are_approximate
              ? t('center.approximate')
              : `${center.latitude.toFixed(4)}, ${center.longitude.toFixed(4)}`}
        </Row>
      </DetailSection>

      <DetailSection title={t('detail.access')}>
        <Row label={t('center.wheelchair')}>
          <TriStateValue value={center.wheelchair_accessible} />
        </Row>
        <Row label={t('center.publicTransport')}>
          <TriStateValue value={center.public_transport_accessible} />
          {center.public_transport_info ? (
            <span className="mt-0.5 block text-ink-700">{center.public_transport_info}</span>
          ) : null}
        </Row>
        <Row label={t('center.parking')}>
          <TriStateValue value={center.parking_available} />
        </Row>
        <Row label={t('center.cnam')}>
          <TriStateValue value={center.cnam_convention} />
        </Row>
        <Row label={t('center.costInfo')}>
          <TextOrUnknown value={center.cost_info} />
        </Row>
        <Row label={t('center.languages')}>
          <TextOrUnknown
            value={center.languages.map((code) => t(`common:enum.Language.${code}`)).join(', ')}
          />
        </Row>
      </DetailSection>

      <DetailSection title={t('center.services')}>
        <ServiceList services={center.services} detailed />
      </DetailSection>
    </div>
  );
}

function DetailSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold tracking-wide text-brand-900 uppercase">{title}</h3>
      <dl className="flex flex-col gap-2">{children}</dl>
    </section>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5 text-sm sm:grid-cols-[11rem_1fr] sm:gap-3">
      <dt className="text-ink-600">{label}</dt>
      <dd className="break-words text-ink-900">{children}</dd>
    </div>
  );
}
