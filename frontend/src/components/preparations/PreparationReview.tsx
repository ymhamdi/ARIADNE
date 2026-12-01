import { CircleCheck, Plus, RotateCcw, Save, Share2, ShieldCheck, Undo2 } from 'lucide-react';
import { useId, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import {
  Alert,
  Button,
  ButtonLink,
  Card,
  cn,
  formatDate,
  FormField,
  Input,
  ProvenanceBadge,
  Textarea,
} from '@/components/ui';
import type { ConsultationOut, DocumentOut, PreparationContent, PreparationOut } from '@/types/api';

import { PrepItemCard } from './PrepItemCard';
import {
  allItems,
  MAX_ITEM_LENGTH,
  MAX_ITEMS_PER_SECTION,
  MAX_SUMMARY_LENGTH,
  newItemId,
  patientItem,
  REVIEW_SECTIONS,
  sectionItems,
  withSectionItems,
  type ReviewSection,
} from './prepContent';

export interface PreparationReviewProps {
  preparation: PreparationOut;
  /** The patient's working copy (initialised from `preparation.content`). */
  draft: PreparationContent;
  onDraftChange: (next: PreparationContent) => void;
  dirty: boolean;
  onSave: () => void;
  onReset: () => void;
  saving: boolean;
  onStatusChange: (status: 'draft' | 'ready') => void;
  statusPending: boolean;
  documents: readonly DocumentOut[];
  consultations: readonly ConsultationOut[];
}

/**
 * Step 2: every item shows its provenance (patient / document / consultation / IA), its quote and
 * references; the patient edits, removes or adds items, then marks the preparation as ready.
 */
export function PreparationReview({
  preparation,
  draft,
  onDraftChange,
  dirty,
  onSave,
  onReset,
  saving,
  onStatusChange,
  statusPending,
  documents,
  consultations,
}: PreparationReviewProps) {
  const { t, i18n } = useTranslation('preparations');
  const summaryId = useId();
  const documentMap = new Map(documents.map((document) => [document.id, document]));
  const consultationMap = new Map(
    consultations.map((consultation) => [consultation.id, consultation]),
  );
  const knownIds = new Set(
    [...allItems(preparation.content), ...allItems(preparation.ai_draft)].map((item) => item.id),
  );
  const { validation, ai } = preparation;

  const setSection = (section: ReviewSection, items: PreparationContent['symptoms']) =>
    onDraftChange(withSectionItems(draft, section, items));

  return (
    <div className="flex flex-col gap-5">
      <Alert variant="info" icon={ShieldCheck}>
        {t('editor.disclaimer')}
      </Alert>

      {validation || ai ? (
        <Card padding="sm" className="sm:p-5">
          <h2 className="text-base font-semibold text-ink-900">{t('review.validationTitle')}</h2>
          {validation ? (
            <p className="mt-1 text-sm text-ink-700">
              {t('review.validationCounts', {
                total: validation.items_total,
                rejected: validation.items_rejected,
              })}
            </p>
          ) : null}
          {validation && validation.warnings.length > 0 ? (
            <ul className="mt-2 list-disc ps-5 text-sm text-warning-700">
              {validation.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
          {ai && preparation.generated_at ? (
            <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-600">
              <ProvenanceBadge origin="ai" compact />
              {t('review.aiMeta', {
                date: formatDate(preparation.generated_at, 'datetime', i18n.language),
                model: ai.model,
                seconds: new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 }).format(
                  ai.latency_ms / 1000,
                ),
              })}
            </p>
          ) : null}
        </Card>
      ) : null}

      <Card padding="sm" className="sm:p-5">
        <FormField label={t('review.summary')} hint={t('review.summaryHint')} id={summaryId}>
          <Textarea
            rows={3}
            maxLength={MAX_SUMMARY_LENGTH}
            value={draft.summary}
            onChange={(event) => onDraftChange({ ...draft, summary: event.target.value })}
          />
        </FormField>
      </Card>

      {REVIEW_SECTIONS.map((section) => {
        const items = sectionItems(draft, section);
        const max = section === 'reason' ? 1 : MAX_ITEMS_PER_SECTION;
        const titleId = `prep-section-${section}`;
        return (
          <Card
            as="section"
            key={section}
            aria-labelledby={titleId}
            padding="sm"
            className="sm:p-5"
          >
            <h2 id={titleId} className="text-base font-semibold text-ink-900">
              {t(`review.sections.${section}`)}
            </h2>
            {section === 'gaps' ? (
              <p className="text-sm text-ink-600">{t('review.gapsHint')}</p>
            ) : null}
            {items.length > 0 ? (
              <ul className="mt-3 flex flex-col gap-2">
                {items.map((item) => (
                  <PrepItemCard
                    key={item.id}
                    item={item}
                    documents={documentMap}
                    consultations={consultationMap}
                    onChange={(text) =>
                      setSection(
                        section,
                        items.map((current) =>
                          current.id === item.id
                            ? {
                                ...current,
                                text,
                                edited:
                                  knownIds.has(current.id) && text !== current.text
                                    ? true
                                    : current.edited,
                              }
                            : current,
                        ),
                      )
                    }
                    onRemove={() =>
                      setSection(
                        section,
                        items.filter((current) => current.id !== item.id),
                      )
                    }
                  />
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-ink-600 italic">{t('review.sectionEmpty')}</p>
            )}
            {items.length < max ? (
              <AddItemForm
                sectionLabel={t(`review.sections.${section}`)}
                onAdd={(text) =>
                  setSection(section, [
                    ...items,
                    patientItem(newItemId(draft, preparation.content, preparation.ai_draft), text),
                  ])
                }
              />
            ) : null}
          </Card>
        );
      })}

      {/* Sticky only while there are unsaved changes, so it never hides content needlessly. */}
      <div
        className={cn(
          'flex flex-col gap-3 rounded-xl border border-ink-200 bg-white p-3 sm:flex-row sm:items-center sm:justify-between',
          dirty && 'sticky bottom-20 z-10 border-warning-100 shadow-md lg:bottom-4',
        )}
      >
        <p className="text-sm font-medium text-ink-700" aria-live="polite">
          {dirty ? t('review.unsaved') : null}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="ghost"
            leftIcon={RotateCcw}
            disabled={!dirty || saving}
            onClick={onReset}
          >
            {t('review.reset')}
          </Button>
          <Button leftIcon={Save} disabled={!dirty} loading={saving} onClick={onSave}>
            {t('review.save')}
          </Button>
        </div>
      </div>

      <Card
        as="section"
        aria-labelledby="prep-status-title"
        tone={preparation.status === 'ready' ? 'brand' : 'default'}
      >
        <h2 id="prep-status-title" className="text-base font-semibold text-ink-900">
          {t(`common:enum.PreparationStatus.${preparation.status}`)}
        </h2>
        {preparation.status === 'ready' ? (
          <>
            <p className="mt-1 flex items-start gap-2 text-sm text-ink-700">
              <CircleCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
              {t('review.isReady')}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <ButtonLink to="/patient/sharing" leftIcon={Share2}>
                {t('review.goShare')}
              </ButtonLink>
              <Button
                variant="secondary"
                leftIcon={Undo2}
                loading={statusPending}
                onClick={() => onStatusChange('draft')}
              >
                {t('review.backToDraft')}
              </Button>
            </div>
          </>
        ) : (
          <>
            <p className="mt-1 text-sm text-ink-700">{t('review.readyHint')}</p>
            <div className="mt-3">
              <Button
                leftIcon={CircleCheck}
                loading={statusPending}
                onClick={() => onStatusChange('ready')}
              >
                {t('review.ready')}
              </Button>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}

function AddItemForm({
  sectionLabel,
  onAdd,
}: {
  sectionLabel: string;
  onAdd: (text: string) => void;
}) {
  const { t } = useTranslation('preparations');
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = text.trim();
    if (!value) {
      setError(t('review.itemRequired'));
      return;
    }
    onAdd(value);
    setText('');
    setError(null);
  };
  return (
    <form
      noValidate
      onSubmit={submit}
      className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-start"
    >
      <FormField
        label={t('review.addItemLabel', { section: sectionLabel })}
        labelHidden
        error={error}
        className="flex-1"
      >
        <Input
          value={text}
          maxLength={MAX_ITEM_LENGTH}
          placeholder={t('review.addPlaceholder')}
          onChange={(event) => setText(event.target.value)}
        />
      </FormField>
      <Button type="submit" variant="secondary" leftIcon={Plus}>
        {t('review.addItem')}
      </Button>
    </form>
  );
}
