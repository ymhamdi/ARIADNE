import { CircleCheck, CircleQuestionMark, CircleX } from 'lucide-react';
import { useId } from 'react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/components/ui';
import type { MatchReason } from '@/types/api';

type ReasonState = 'matched' | 'notMatched' | 'unknown';

const STATES = {
  matched: { icon: CircleCheck, className: 'text-success-700' },
  notMatched: { icon: CircleX, className: 'text-danger-700' },
  unknown: { icon: CircleQuestionMark, className: 'text-ink-600' },
} as const;

export function reasonState(matched: boolean | null): ReasonState {
  if (matched === null) return 'unknown';
  return matched ? 'matched' : 'notMatched';
}

/**
 * Field-level explanations built by the server from stored directory fields (never by the LLM).
 * `matched: null` = the directory does not know → "Information non disponible", never "non".
 */
export function MatchReasonList({ reasons }: { reasons: readonly MatchReason[] }) {
  const { t } = useTranslation('navigator');
  const titleId = useId();
  if (reasons.length === 0) return null;
  return (
    <section aria-labelledby={titleId} className="rounded-lg bg-ink-50 p-3">
      <h4 id={titleId} className="text-sm font-semibold text-ink-900">
        {t('result.matchTitle')}
      </h4>
      <ul className="mt-2 flex flex-col gap-2">
        {reasons.map((reason, index) => {
          const state = reasonState(reason.matched);
          const { icon: Icon, className } = STATES[state];
          return (
            <li
              key={`${reason.criterion}-${index}`}
              data-state={state}
              className="flex items-start gap-2 text-sm"
            >
              <Icon aria-hidden className={cn('mt-0.5 size-4 shrink-0', className)} />
              <div className="min-w-0">
                <p>
                  <span className="font-medium text-ink-900">{reason.label}</span>
                  {' — '}
                  <span className={cn('font-medium', className)}>{t(`result.${state}`)}</span>
                </p>
                {reason.evidence ? <p className="text-ink-600">{reason.evidence}</p> : null}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
