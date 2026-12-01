import { MapPinOff } from 'lucide-react';
import { lazy, Suspense } from 'react';
import { useTranslation } from 'react-i18next';

import { cn, Skeleton } from '@/components/ui';
import type { CenterOut } from '@/types/api';

import type { MapPoint } from './CentersMap';

const CentersMap = lazy(() => import('./CentersMap'));

/** Centres that have stored coordinates (nothing is geocoded or invented). */
export function centersToPoints(
  centers: readonly CenterOut[],
  subtitle: (center: CenterOut) => string,
): MapPoint[] {
  const seen = new Set<number>();
  const points: MapPoint[] = [];
  for (const center of centers) {
    if (center.latitude === null || center.longitude === null || seen.has(center.id)) continue;
    seen.add(center.id);
    points.push({
      id: center.id,
      name: center.name,
      subtitle: subtitle(center),
      latitude: center.latitude,
      longitude: center.longitude,
      approximate: center.coordinates_are_approximate,
      synthetic: center.verification_status === 'synthetic_demo',
    });
  }
  return points;
}

export interface MapPanelProps {
  centers: readonly CenterOut[];
  selectedId?: number | null;
  onSelect?: (id: number) => void;
  /** Tailwind height classes of the map box. */
  heightClassName?: string;
  className?: string;
}

/** Map + caption; the list next to it carries the same information (the map is not required). */
export function MapPanel({
  centers,
  selectedId = null,
  onSelect,
  heightClassName = 'h-64 sm:h-80',
  className,
}: MapPanelProps) {
  const { t } = useTranslation('directory');
  const points = centersToPoints(centers, (center) => `${center.city}, ${center.governorate}`);

  if (points.length === 0) {
    return (
      <p
        className={cn(
          'flex items-center gap-2 rounded-lg border border-dashed border-ink-300 bg-ink-50 p-4 text-sm text-ink-600',
          className,
        )}
      >
        <MapPinOff aria-hidden className="size-4 shrink-0" />
        {t('map.noPoints')}
      </p>
    );
  }

  const anyApproximate = points.some((point) => point.approximate);
  return (
    <figure className={cn('flex flex-col gap-2', className)}>
      {/* `isolate` keeps Leaflet's z-indexes below the app's header, drawers and dialogs. */}
      <div
        role="region"
        aria-label={t('map.label')}
        className={cn(
          'isolate overflow-hidden rounded-xl border border-ink-200 bg-ink-100',
          heightClassName,
        )}
      >
        <Suspense
          fallback={
            <div role="status" className="h-full w-full">
              <span className="sr-only">{t('map.loading')}</span>
              <Skeleton className="h-full w-full rounded-none" />
            </div>
          }
        >
          <CentersMap points={points} selectedId={selectedId} onSelect={onSelect} />
        </Suspense>
      </div>
      <figcaption className="text-xs text-ink-600">
        {t('map.caption')} {anyApproximate ? t('map.approximateCaption') : null}
      </figcaption>
    </figure>
  );
}
