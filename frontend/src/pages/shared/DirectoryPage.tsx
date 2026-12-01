import { Building, Info, SlidersHorizontal } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';

import { CenterCard } from '@/components/directory/CenterCard';
import { CenterDetail } from '@/components/directory/CenterDetail';
import {
  countActiveFilters,
  DirectoryFilters,
  EMPTY_DIRECTORY_FILTERS,
  toCenterFilters,
  type DirectoryFilterValues,
} from '@/components/directory/DirectoryFilters';
import { MapPanel } from '@/components/directory/MapPanel';
import { useDebouncedValue } from '@/components/directory/useDebouncedValue';
import {
  Alert,
  Button,
  Card,
  Drawer,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Pagination,
  SyntheticDataBadge,
} from '@/components/ui';
import { useCenter, useCenters, useGovernorates, useSpecialties } from '@/services/api/directory';

const PAGE_SIZE = 10;

/** Directory for every signed-in role: filters, paginated list, map and a detail panel. */
export default function DirectoryPage() {
  const { t } = useTranslation('directory');
  const [filters, setFilters] = useState<DirectoryFilterValues>(EMPTY_DIRECTORY_FILTERS);
  const [offset, setOffset] = useState(0);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedParam = Number(searchParams.get('center'));
  const selectedId =
    Number.isInteger(selectedParam) && selectedParam > 0 ? selectedParam : undefined;

  const debouncedQ = useDebouncedValue(filters.q);
  const centers = useCenters({
    ...toCenterFilters({ ...filters, q: debouncedQ }),
    limit: PAGE_SIZE,
    offset,
  });
  const governorates = useGovernorates();
  const specialties = useSpecialties();
  const selected = useCenter(selectedId);
  const activeCount = countActiveFilters(filters);

  const changeFilters = (next: DirectoryFilterValues) => {
    setFilters(next);
    setOffset(0);
  };
  const openCenter = (id: number) =>
    setSearchParams((previous) => {
      const next = new URLSearchParams(previous);
      next.set('center', String(id));
      return next;
    });
  const closeCenter = () =>
    setSearchParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete('center');
      return next;
    });

  const filterForm = (
    <DirectoryFilters
      value={filters}
      onChange={changeFilters}
      governorates={governorates.data ?? []}
      specialties={specialties.data ?? []}
    />
  );
  const items = centers.data?.items ?? [];

  return (
    <>
      <PageHeader
        title={t('title')}
        description={t('description')}
        actions={
          <Button
            variant="secondary"
            leftIcon={SlidersHorizontal}
            onClick={() => setFiltersOpen(true)}
            className="lg:hidden"
          >
            {activeCount > 0
              ? t('filters.openWithCount', { count: activeCount })
              : t('filters.open')}
          </Button>
        }
      />

      <p className="mb-5 flex flex-wrap items-center gap-2 text-sm text-ink-700">
        <SyntheticDataBadge />
        {t('syntheticNotice')}
      </p>

      {governorates.isError || specialties.isError ? (
        <Alert
          variant="warning"
          className="mb-5"
          actions={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                void governorates.refetch();
                void specialties.refetch();
              }}
            >
              {t('common:actions.retry')}
            </Button>
          }
        >
          {t('common:errors.generic')}
        </Alert>
      ) : null}

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <aside aria-label={t('filters.title')} className="hidden lg:block">
          <Card padding="sm" className="lg:sticky lg:top-6">
            <h2 className="mb-3 text-base font-semibold text-ink-900">{t('filters.title')}</h2>
            {filterForm}
          </Card>
        </aside>

        <div className="flex min-w-0 flex-col gap-5">
          {centers.isPending ? (
            <LoadingState />
          ) : centers.isError ? (
            <ErrorState
              error={centers.error}
              onRetry={() => void centers.refetch()}
              retrying={centers.isFetching}
            />
          ) : items.length === 0 ? (
            <EmptyState
              icon={Building}
              title={t('list.emptyTitle')}
              description={t('list.emptyDescription')}
              action={
                activeCount > 0 ? (
                  <Button
                    variant="secondary"
                    onClick={() => changeFilters(EMPTY_DIRECTORY_FILTERS)}
                  >
                    {t('filters.reset')}
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <>
              <MapPanel
                centers={items}
                selectedId={selectedId ?? null}
                onSelect={openCenter}
                heightClassName="h-56 sm:h-72"
              />
              <h2 className="text-base font-semibold text-ink-900" aria-live="polite">
                {t('list.count', { count: centers.data.total })}
              </h2>
              <ul className="flex flex-col gap-4" aria-busy={centers.isFetching}>
                {items.map((center) => (
                  <li key={center.id}>
                    <CenterCard
                      center={center}
                      selected={center.id === selectedId}
                      headingLevel="h3"
                      actions={
                        <Button
                          variant="secondary"
                          size="sm"
                          leftIcon={Info}
                          onClick={() => openCenter(center.id)}
                          aria-label={t('list.detailsOf', { name: center.name })}
                        >
                          {t('list.details')}
                        </Button>
                      }
                    />
                  </li>
                ))}
              </ul>
              <Pagination
                total={centers.data.total}
                limit={PAGE_SIZE}
                offset={offset}
                onOffsetChange={(next) => {
                  setOffset(next);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              />
            </>
          )}
        </div>
      </div>

      <Drawer
        open={filtersOpen}
        onClose={() => setFiltersOpen(false)}
        title={t('filters.title')}
        footer={
          <Button className="w-full" onClick={() => setFiltersOpen(false)}>
            {t('filters.apply')}
            {centers.data ? ` (${centers.data.total})` : null}
          </Button>
        }
      >
        <div className="p-5">{filterForm}</div>
      </Drawer>

      <Drawer open={selectedId !== undefined} onClose={closeCenter} title={t('detail.title')}>
        <div className="p-5">
          {selected.isPending ? (
            <LoadingState />
          ) : selected.isError ? (
            <ErrorState
              error={selected.error}
              description={t('detail.notFound')}
              onRetry={() => void selected.refetch()}
              retrying={selected.isFetching}
              compact
            />
          ) : (
            <CenterDetail center={selected.data} />
          )}
        </div>
      </Drawer>
    </>
  );
}
