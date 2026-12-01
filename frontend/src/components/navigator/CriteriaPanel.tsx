import { CircleQuestionMark, SlidersHorizontal } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Badge, Button, Card, ProvenanceBadge, type BadgeTone } from '@/components/ui';
import type { NavigatorResponse, SearchStatus } from '@/types/api';

const STATUS_TONES: Record<SearchStatus, BadgeTone> = {
  ready: 'success',
  needs_more_information: 'warning',
  out_of_scope: 'danger',
};

export interface CriteriaPanelProps {
  response: NavigatorResponse;
  /** Opens the structured search pre-filled with these criteria. */
  onRefine: () => void;
}

/** What the search used: criteria (AI-extracted or chosen), missing information, AI meta. */
export function CriteriaPanel({ response, onRefine }: CriteriaPanelProps) {
  const { t, i18n } = useTranslation('navigator');
  const { criteria, ai, mode } = response;
  const none = <span className="text-ink-600 italic">{t('criteria.none')}</span>;

  return (
    <Card as="section" aria-labelledby="navigator-criteria-title" padding="sm" className="sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="navigator-criteria-title" className="text-base font-semibold text-ink-900">
          {mode === 'ai' ? t('results.modeAi') : t('results.modeStructured')}
        </h2>
        <div className="flex flex-wrap gap-2">
          {mode === 'ai' ? (
            <ProvenanceBadge origin="ai" label={t('criteria.aiExtracted')} />
          ) : (
            <ProvenanceBadge origin="patient" />
          )}
          <Badge tone={STATUS_TONES[criteria.search_status]}>
            {t(`criteria.status.${criteria.search_status}`)}
          </Badge>
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <CriteriaGroup label={t('criteria.service')}>
          {criteria.requested_service ? <Chip>{criteria.requested_service}</Chip> : none}
        </CriteriaGroup>
        <CriteriaGroup label={t('criteria.location')}>
          {criteria.location ? (
            <Chip tone={criteria.location_resolved ? 'brand' : 'warning'}>
              {criteria.location}
              {criteria.location_resolved ? null : ` (${t('criteria.locationUnresolved')})`}
            </Chip>
          ) : (
            none
          )}
          {criteria.governorates.length > 0 ? (
            <span className="mt-1 block w-full text-xs text-ink-600">
              {t('criteria.governorates', { list: criteria.governorates.join(', ') })}
            </span>
          ) : null}
        </CriteriaGroup>
        <CriteriaGroup label={t('criteria.preferences')}>
          {criteria.preferences.length > 0
            ? criteria.preferences.map((code) => (
                <Chip key={code}>{t(`common:enum.PreferenceCode.${code}`)}</Chip>
              ))
            : none}
        </CriteriaGroup>
      </dl>

      {criteria.missing_information.length > 0 ? (
        <div className="mt-4 rounded-lg border border-warning-100 bg-warning-50 p-3">
          <p className="text-sm font-semibold text-warning-700">{t('criteria.missingTitle')}</p>
          <ul className="mt-1.5 flex flex-col gap-1.5">
            {criteria.missing_information.map((item) => (
              <li key={item.field} className="flex items-start gap-2 text-sm text-ink-900">
                <CircleQuestionMark
                  aria-hidden
                  className="mt-0.5 size-4 shrink-0 text-warning-700"
                />
                {item.question}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        {ai ? (
          <p className="text-xs text-ink-600" aria-label={t('criteria.aiMetaLabel')}>
            {t('criteria.aiMeta', {
              model: ai.model,
              seconds: new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 }).format(
                ai.latency_ms / 1000,
              ),
              version: ai.prompt_version,
            })}
          </p>
        ) : (
          <span />
        )}
        {criteria.search_status !== 'out_of_scope' ? (
          <Button variant="secondary" size="sm" leftIcon={SlidersHorizontal} onClick={onRefine}>
            {t('criteria.refine')}
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

function CriteriaGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <dt className="text-xs font-semibold tracking-wide text-ink-600 uppercase">{label}</dt>
      <dd className="flex flex-wrap gap-1.5 text-sm">{children}</dd>
    </div>
  );
}

function Chip({ children, tone = 'brand' }: { children: ReactNode; tone?: 'brand' | 'warning' }) {
  return (
    <Badge tone={tone} size="md">
      {children}
    </Badge>
  );
}
