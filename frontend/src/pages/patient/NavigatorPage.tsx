import { ListFilter } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AIErrorAlert } from '@/components/navigator/AIErrorAlert';
import { getAIFailureCode } from '@/components/navigator/aiErrors';
import { NavigatorQueryForm } from '@/components/navigator/NavigatorQueryForm';
import { NavigatorResults } from '@/components/navigator/NavigatorResults';
import { StructuredSearchForm } from '@/components/navigator/StructuredSearchForm';
import {
  AIStatusIndicator,
  Alert,
  Button,
  Card,
  LoadingState,
  PageHeader,
  Tabs,
} from '@/components/ui';
import { useNavigatorSearch } from '@/services/api/navigator';
import { toApiError } from '@/services/http';
import type { NavigatorSearchIn, StructuredCriteriaIn } from '@/types/api';

type Mode = 'ai' | 'structured';

/**
 * AI Care Navigator (docs/ARCHITECTURE.md §5.1): free text → criteria extracted by the local LLM
 * → deterministic directory search. On any AI failure the structured search (same endpoint,
 * `criteria`, no LLM) is offered; nothing is ever faked.
 */
export default function NavigatorPage() {
  const { t } = useTranslation('navigator');
  const search = useNavigatorSearch();
  const [tab, setTab] = useState<Mode>('ai');
  const [lastMode, setLastMode] = useState<Mode | null>(null);
  const [prefill, setPrefill] = useState<{ key: number; criteria?: StructuredCriteriaIn }>({
    key: 0,
  });

  const run = (input: NavigatorSearchIn, mode: Mode) => {
    setLastMode(mode);
    search.mutate(input);
  };
  const runStructured = (criteria: StructuredCriteriaIn) => run({ criteria }, 'structured');

  const aiFailure = lastMode === 'ai' && search.isError ? getAIFailureCode(search.error) : null;
  const otherError = search.isError && !aiFailure ? toApiError(search.error) : null;
  const response = search.isPending ? undefined : search.data;

  const refine = () => {
    const criteria = response?.criteria;
    setPrefill((previous) => ({
      key: previous.key + 1,
      criteria: criteria
        ? {
            specialty_code: criteria.requested_service_code,
            location: criteria.location,
            preferences: criteria.preferences,
          }
        : undefined,
    }));
    setTab('structured');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const firstLineSearch = () => {
    const criteria = response?.criteria;
    runStructured({
      specialty_code: 'general_medicine',
      location: criteria?.location_resolved ? criteria.location : null,
      preferences: criteria?.preferences ?? [],
    });
  };

  const structuredPending = search.isPending && lastMode === 'structured';
  const errorAlert = otherError ? (
    <Alert variant="danger" live title={t('aiErrors.generic.title')}>
      {otherError.message}
    </Alert>
  ) : null;

  return (
    <>
      <PageHeader
        title={t('title')}
        description={t('description')}
        actions={<AIStatusIndicator />}
      />
      <Tabs
        label={t('tabs.label')}
        value={tab}
        onValueChange={(id) => setTab(id === 'structured' ? 'structured' : 'ai')}
        items={[
          {
            id: 'ai',
            label: t('tabs.ai'),
            content: (
              <div className="flex flex-col gap-4">
                <Card>
                  <NavigatorQueryForm
                    onSearch={(query) => run({ query }, 'ai')}
                    pending={search.isPending && lastMode === 'ai'}
                  />
                </Card>
                {aiFailure ? (
                  <>
                    <AIErrorAlert error={search.error} />
                    <Card as="section" aria-labelledby="navigator-fallback-title">
                      <h2
                        id="navigator-fallback-title"
                        className="text-base font-semibold text-ink-900"
                      >
                        {t('aiErrors.fallbackTitle')}
                      </h2>
                      <p className="mt-1 mb-4 text-sm text-ink-600">
                        {t('aiErrors.fallbackIntro')}
                      </p>
                      <StructuredSearchForm onSearch={runStructured} pending={structuredPending} />
                    </Card>
                  </>
                ) : null}
                {lastMode === 'ai' ? errorAlert : null}
              </div>
            ),
          },
          {
            id: 'structured',
            label: t('tabs.structured'),
            content: (
              <div className="flex flex-col gap-4">
                <Card>
                  <p className="mb-4 flex items-start gap-2 text-sm text-ink-600">
                    <ListFilter aria-hidden className="mt-0.5 size-4 shrink-0 text-brand-700" />
                    {t('structured.intro')}
                  </p>
                  <StructuredSearchForm
                    key={prefill.key}
                    initial={prefill.criteria}
                    onSearch={runStructured}
                    pending={structuredPending}
                  />
                </Card>
                {lastMode === 'structured' ? errorAlert : null}
              </div>
            ),
          },
        ]}
      />

      <div aria-live="polite" className="sr-only">
        {response
          ? t('results.announce', {
              count: response.results.length + response.nearby_results.length,
            })
          : null}
      </div>

      <div className="mt-6" aria-busy={search.isPending}>
        {search.isPending ? (
          <Card>
            <LoadingState
              label={lastMode === 'ai' ? t('query.searching') : t('structured.searching')}
            />
          </Card>
        ) : response ? (
          <section aria-label={t('results.regionLabel')}>
            <NavigatorResults
              response={response}
              onRefine={refine}
              onFirstLineSearch={firstLineSearch}
              pending={search.isPending}
            />
            <div className="mt-6 flex justify-center">
              <Button
                variant="ghost"
                onClick={() => {
                  search.reset();
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                {t('results.newSearch')}
              </Button>
            </div>
          </section>
        ) : null}
      </div>
    </>
  );
}
