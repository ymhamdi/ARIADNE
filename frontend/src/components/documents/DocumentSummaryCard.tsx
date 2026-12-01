import { FileSearch, Quote, Sparkles } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { AIErrorAlert } from '@/components/navigator/AIErrorAlert';
import {
  Alert,
  Button,
  Card,
  CardHeader,
  formatDate,
  LoadingState,
  ProvenanceBadge,
} from '@/components/ui';
import { useSummarizeDocument } from '@/services/api/documents';
import { toApiError } from '@/services/http';
import type { DocumentDetailOut, GroundedItem } from '@/types/api';

export interface DocumentSummaryCardProps {
  document: DocumentDetailOut;
  /** Opens the manual text editor (the non-AI path when the document has no text). */
  onEnterText: () => void;
}

/** Grounded AI summary: every key point and date carries its verified verbatim quote. */
export function DocumentSummaryCard({ document, onEnterText }: DocumentSummaryCardProps) {
  const { t, i18n } = useTranslation('documents');
  const summarize = useSummarizeDocument();
  const summary = document.ai_summary;
  const error = summarize.isError ? toApiError(summarize.error) : null;
  const noText = !document.has_text || error?.code === 'no_text_available';

  const generate = () => summarize.mutate(document.id);

  return (
    <Card as="section" aria-labelledby="document-summary-title">
      <CardHeader
        titleId="document-summary-title"
        title={t('summary.title')}
        icon={<Sparkles aria-hidden className="size-5 text-ai" />}
        description={t('summary.intro')}
        actions={
          document.has_text ? (
            <Button
              variant={summary ? 'secondary' : 'primary'}
              leftIcon={Sparkles}
              loading={summarize.isPending}
              onClick={generate}
            >
              {summary ? t('summary.regenerate') : t('summary.generate')}
            </Button>
          ) : null
        }
      />

      <div className="mt-4 flex flex-col gap-4" aria-live="polite">
        {summarize.isPending ? (
          <LoadingState label={t('summary.generating')} />
        ) : noText ? (
          <Alert
            variant="info"
            title={t('summary.noTextTitle')}
            actions={
              <Button variant="secondary" size="sm" onClick={onEnterText}>
                {t('text.enter')}
              </Button>
            }
          >
            {error?.code === 'no_text_available' ? error.message : t('summary.noText')}
          </Alert>
        ) : error ? (
          <AIErrorAlert error={summarize.error}>
            <p className="mt-1">{t('summary.nonAiPath')}</p>
          </AIErrorAlert>
        ) : null}

        {summary && !summarize.isPending ? (
          <div className="flex flex-col gap-5">
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-600">
              <ProvenanceBadge origin="ai" />
              <span>
                {t('summary.generatedAt', {
                  date: formatDate(summary.generated_at, 'datetime', i18n.language),
                })}
              </span>
              <span aria-hidden>·</span>
              <span>
                {t('summary.model', { model: summary.model, version: summary.prompt_version })}
              </span>
            </div>
            {summary.summary ? (
              <p className="text-base leading-relaxed text-ink-900">{summary.summary}</p>
            ) : null}
            <GroundedList title={t('summary.keyPoints')} items={summary.key_points} />
            <GroundedList title={t('summary.dates')} items={summary.dates} />
            <div className="rounded-lg border border-ink-200 bg-ink-50 p-3 text-sm">
              <p className="flex items-center gap-2 font-medium text-ink-900">
                <FileSearch aria-hidden className="size-4 shrink-0 text-brand-700" />
                {t('summary.grounding', {
                  verified: summary.grounding.items_verified,
                  rejected: summary.grounding.items_rejected,
                })}
              </p>
              {summary.grounding.items_rejected > 0 ? (
                <p className="mt-1 text-ink-600">{t('summary.groundingRejected')}</p>
              ) : null}
            </div>
            {summary.limitations.length > 0 ? (
              <div>
                <h3 className="text-sm font-semibold text-ink-900">{t('summary.limitations')}</h3>
                <ul className="mt-1.5 list-disc ps-5 text-sm text-ink-700">
                  {summary.limitations.map((limitation) => (
                    <li key={limitation}>{limitation}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            <Alert variant="warning">{summary.disclaimer}</Alert>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

function GroundedList({ title, items }: { title: string; items: readonly GroundedItem[] }) {
  const { t } = useTranslation('documents');
  if (items.length === 0) return null;
  return (
    <div>
      <h3 className="text-sm font-semibold text-ink-900">{title}</h3>
      <ul className="mt-2 flex flex-col gap-3">
        {items.map((item, index) => (
          <li
            key={`${index}-${item.text}`}
            className="rounded-lg border border-ai-100 bg-ai-50/50 p-3"
          >
            <p className="text-sm text-ink-900">{item.text}</p>
            <blockquote className="mt-2 border-s-4 border-info-100 ps-3 text-sm text-ink-700">
              <p className="flex items-center gap-1 text-xs font-medium text-info-700">
                <Quote aria-hidden className="size-3.5" />
                {t('summary.quote')}
              </p>
              <p className="mt-0.5 italic">« {item.quote} »</p>
            </blockquote>
          </li>
        ))}
      </ul>
    </div>
  );
}
