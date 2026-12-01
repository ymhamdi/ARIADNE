import { CalendarPlus, MapPin, Navigation } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { CenterCard } from '@/components/directory/CenterCard';
import { Badge, Button, ButtonLink } from '@/components/ui';
import type { NavigatorResult } from '@/types/api';

import { MatchReasonList } from './MatchReasonList';

export interface NavigatorResultCardProps {
  result: NavigatorResult;
  selected?: boolean;
  onShowOnMap?: (centerId: number) => void;
}

export function resultCardId(centerId: number): string {
  return `navigator-center-${centerId}`;
}

/** A directory centre returned by the navigator, with the field-level reasons of the match. */
export function NavigatorResultCard({
  result,
  selected = false,
  onShowOnMap,
}: NavigatorResultCardProps) {
  const { t, i18n } = useTranslation('navigator');
  const { center } = result;
  const hasCoordinates = center.latitude !== null && center.longitude !== null;
  const distance =
    result.distance_km === null
      ? null
      : new Intl.NumberFormat(i18n.language, {
          maximumFractionDigits: result.distance_km < 10 ? 1 : 0,
        }).format(result.distance_km);

  return (
    <CenterCard
      id={resultCardId(center.id)}
      center={center}
      selected={selected}
      highlightServiceIds={result.matched_service_ids}
      meta={
        distance !== null || !result.in_requested_location ? (
          <>
            {distance !== null ? (
              <Badge tone="neutral" icon={Navigation}>
                {t('result.distance', { km: distance })}
              </Badge>
            ) : null}
            {result.in_requested_location ? null : (
              <Badge tone="warning">{t('result.outsideLocation')}</Badge>
            )}
          </>
        ) : null
      }
      actions={
        <>
          {hasCoordinates && onShowOnMap ? (
            <Button
              variant="secondary"
              size="sm"
              leftIcon={MapPin}
              onClick={() => onShowOnMap(center.id)}
            >
              {t('result.showOnMap')}
            </Button>
          ) : null}
          <ButtonLink
            to="/patient/care?tab=appointments"
            variant="ghost"
            size="sm"
            leftIcon={CalendarPlus}
          >
            {t('result.recordAppointment')}
          </ButtonLink>
        </>
      }
    >
      <MatchReasonList reasons={result.match_reasons} />
    </CenterCard>
  );
}
