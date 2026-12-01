import { SearchX } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { MapPanel } from '@/components/directory/MapPanel';
import { EmptyState } from '@/components/ui';
import type { NavigatorResponse } from '@/types/api';

import { CriteriaPanel } from './CriteriaPanel';
import { NavigatorResultCard, resultCardId } from './NavigatorResultCard';
import { NoticeList, SafetyNotices } from './NoticeList';

export interface NavigatorResultsProps {
  response: NavigatorResponse;
  onRefine: () => void;
  onFirstLineSearch: () => void;
  pending: boolean;
}

const MAP_ID = 'navigator-results-map';

/** Safety notice first, then criteria, notices, results (+ nearby) and the map. */
export function NavigatorResults({
  response,
  onRefine,
  onFirstLineSearch,
  pending,
}: NavigatorResultsProps) {
  const { t } = useTranslation('navigator');
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const { results, nearby_results: nearby, criteria, notices } = response;
  const allCenters = [...results, ...nearby].map((result) => result.center);

  const showOnMap = (centerId: number) => {
    setSelectedId(centerId);
    document.getElementById(MAP_ID)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };
  const openCard = (centerId: number) => {
    setSelectedId(centerId);
    const card = document.getElementById(resultCardId(centerId));
    card?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    card?.focus({ preventScroll: true });
  };

  const noResults =
    results.length === 0 && nearby.length === 0 && criteria.search_status === 'ready';

  return (
    <div className="flex flex-col gap-5">
      <SafetyNotices notices={notices} />
      <CriteriaPanel response={response} onRefine={onRefine} />
      <NoticeList
        notices={notices}
        onFirstLineSearch={onFirstLineSearch}
        firstLineLocation={criteria.location_resolved ? criteria.location : null}
        pending={pending}
      />

      {noResults ? (
        <EmptyState
          icon={SearchX}
          title={t('results.emptyTitle')}
          description={t('results.emptyDescription')}
        />
      ) : null}

      {allCenters.length > 0 ? (
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-5">
          <div className="flex min-w-0 flex-col gap-6 lg:col-span-3">
            {results.length > 0 ? (
              <section aria-labelledby="navigator-results-title" className="flex flex-col gap-4">
                <div>
                  <h2 id="navigator-results-title" className="text-lg font-semibold text-ink-900">
                    {t('results.title', { count: results.length })}
                  </h2>
                  <p className="text-sm text-ink-600">{t('result.recordAppointmentHint')}</p>
                </div>
                <ul className="flex flex-col gap-4">
                  {results.map((result) => (
                    <li key={result.center.id}>
                      <NavigatorResultCard
                        result={result}
                        selected={result.center.id === selectedId}
                        onShowOnMap={showOnMap}
                      />
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
            {nearby.length > 0 ? (
              <section aria-labelledby="navigator-nearby-title" className="flex flex-col gap-4">
                <div>
                  <h2 id="navigator-nearby-title" className="text-lg font-semibold text-ink-900">
                    {t('results.nearbyTitle')}
                  </h2>
                  <p className="text-sm text-ink-600">{t('results.nearbyIntro')}</p>
                </div>
                <ul className="flex flex-col gap-4">
                  {nearby.map((result) => (
                    <li key={result.center.id}>
                      <NavigatorResultCard
                        result={result}
                        selected={result.center.id === selectedId}
                        onShowOnMap={showOnMap}
                      />
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
          </div>
          <section
            id={MAP_ID}
            aria-label={t('results.mapTitle')}
            className="scroll-mt-24 lg:sticky lg:top-6 lg:col-span-2"
          >
            <h2 className="mb-2 text-sm font-semibold text-ink-900">{t('results.mapTitle')}</h2>
            <MapPanel
              centers={allCenters}
              selectedId={selectedId}
              onSelect={openCard}
              heightClassName="h-64 sm:h-80 lg:h-[28rem]"
            />
          </section>
        </div>
      ) : null}
    </div>
  );
}
