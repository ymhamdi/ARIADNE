import { Pencil, PenLine, Quote, Trash } from 'lucide-react';
import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { Badge, Button, formatDate, ProvenanceBadge, Textarea } from '@/components/ui';
import type { ConsultationOut, DocumentOut, PrepItem } from '@/types/api';

import { MAX_ITEM_LENGTH } from './prepContent';

export interface PrepItemCardProps {
  item: PrepItem;
  documents: ReadonlyMap<number, DocumentOut>;
  consultations: ReadonlyMap<number, ConsultationOut>;
  onChange?: (text: string) => void;
  onRemove?: () => void;
}

/** One preparation item: provenance badge, text, verbatim quote and the inputs it refers to. */
export function PrepItemCard({
  item,
  documents,
  consultations,
  onChange,
  onRemove,
}: PrepItemCardProps) {
  const { t } = useTranslation('preparations');
  const fieldId = useId();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(item.text);
  const trimmed = text.trim();

  return (
    <li
      className="flex flex-col gap-2 rounded-lg border border-ink-200 bg-white p-3"
      data-origin={item.origin}
    >
      <div className="flex flex-wrap items-center gap-1.5">
        <ProvenanceBadge origin={item.origin} />
        {item.edited ? (
          <Badge tone="neutral" icon={PenLine}>
            {t('review.edited')}
          </Badge>
        ) : null}
      </div>

      {editing ? (
        <div className="flex flex-col gap-2">
          <label htmlFor={fieldId} className="sr-only">
            {t('review.editItemLabel')}
          </label>
          <Textarea
            id={fieldId}
            rows={3}
            value={text}
            maxLength={MAX_ITEM_LENGTH}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setText(item.text);
                setEditing(false);
              }}
            >
              {t('review.cancelEdit')}
            </Button>
            <Button
              size="sm"
              disabled={trimmed === ''}
              onClick={() => {
                onChange?.(trimmed);
                setEditing(false);
              }}
            >
              {t('review.applyEdit')}
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-sm whitespace-pre-wrap text-ink-900">{item.text}</p>
      )}

      {item.quote ? (
        <blockquote className="border-s-4 border-info-100 ps-3 text-sm text-ink-700">
          <p className="flex items-center gap-1 text-xs font-medium text-info-700">
            <Quote aria-hidden className="size-3.5" />
            {t('review.quote')}
          </p>
          <p className="italic">« {item.quote} »</p>
        </blockquote>
      ) : null}

      {item.refs.length > 0 ? (
        <RefList refs={item.refs} documents={documents} consultations={consultations} />
      ) : null}

      {!editing && (onChange || onRemove) ? (
        <div className="flex flex-wrap gap-2">
          {onChange ? (
            <Button
              variant="ghost"
              size="sm"
              leftIcon={Pencil}
              onClick={() => {
                setText(item.text);
                setEditing(true);
              }}
            >
              {t('review.editItem')}
            </Button>
          ) : null}
          {onRemove ? (
            <Button variant="ghost" size="sm" leftIcon={Trash} onClick={onRemove}>
              {t('review.removeItem')}
            </Button>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

/** "Sources : symptôme 1, document « Bilan »" — the patient inputs an item refers to. */
function RefList({
  refs,
  documents,
  consultations,
}: {
  refs: readonly string[];
  documents: ReadonlyMap<number, DocumentOut>;
  consultations: ReadonlyMap<number, ConsultationOut>;
}) {
  const { t, i18n } = useTranslation('preparations');
  const describe = (ref: string): string => {
    if (ref === 'R') return t('review.ref.R');
    const match = /^([SQIDC])(\d+)$/.exec(ref);
    if (!match) return ref;
    const kind = match[1];
    const n = Number(match[2]);
    if (kind === 'D') {
      const document = documents.get(n);
      return document
        ? t('review.ref.D', { title: document.title })
        : t('review.ref.Dunknown', { id: n });
    }
    if (kind === 'C') {
      const consultation = consultations.get(n);
      return consultation
        ? t('review.ref.C', { date: formatDate(consultation.consulted_at, 'date', i18n.language) })
        : t('review.ref.Cunknown', { id: n });
    }
    return t(`review.ref.${kind}`, { n });
  };
  return (
    <p className="text-xs text-ink-600">
      {t('review.refs', { list: refs.map(describe).join(', ') })}
    </p>
  );
}
