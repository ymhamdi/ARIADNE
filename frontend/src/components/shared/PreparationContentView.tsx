import { useTranslation } from 'react-i18next';

import { DateText, ProvenanceBadge } from '@/components/ui';
import type { PrepItem, PreparationContent, PreparationOut } from '@/types/api';

const SECTIONS = ['symptoms', 'history', 'questions', 'to_communicate', 'gaps'] as const;

function Item({ item }: { item: PrepItem }) {
  const { t } = useTranslation('shared');
  return (
    <li className="flex flex-col gap-1.5 rounded-lg border border-ink-100 bg-white p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="min-w-0 flex-1 text-ink-900">{item.text}</p>
        <ProvenanceBadge origin={item.origin} compact />
      </div>
      {item.quote ? (
        <blockquote className="border-s-2 border-info ps-3 text-sm text-ink-700 italic">
          « {item.quote} »
        </blockquote>
      ) : null}
      {item.edited ? <p className="text-xs text-ink-600">{t('prep.edited')}</p> : null}
    </li>
  );
}

/**
 * Read-only view of a READY consultation preparation shared by the patient. Every line keeps its
 * provenance badge (patient / document / past consultation / AI).
 */
export function PreparationContentView({ preparation }: { preparation: PreparationOut }) {
  const { t } = useTranslation('shared');
  const content: PreparationContent | null = preparation.content;
  return (
    <article
      className="rounded-xl border border-ink-200 bg-ink-50 p-4 sm:p-5"
      aria-labelledby={`prep-${preparation.id}`}
    >
      <h3 id={`prep-${preparation.id}`} className="text-lg font-semibold text-ink-900">
        {preparation.title}
      </h3>
      <p className="text-sm text-ink-600">
        {t('prep.updated')} <DateText value={preparation.updated_at} format="datetime" />
      </p>
      {content === null ? (
        <p className="mt-3 text-sm text-ink-600">{t('prep.noContent')}</p>
      ) : (
        <div className="mt-4 flex flex-col gap-5">
          {content.summary ? (
            <section>
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="font-semibold text-ink-800">{t('prep.summary')}</h4>
                <ProvenanceBadge origin={preparation.ai ? 'ai' : 'patient'} compact />
              </div>
              <p className="mt-1 whitespace-pre-line text-ink-900">{content.summary}</p>
              {preparation.ai ? (
                <p className="mt-1 text-xs text-ink-600">{t('prep.aiNotice')}</p>
              ) : null}
            </section>
          ) : null}
          {content.reason ? (
            <section>
              <h4 className="mb-2 font-semibold text-ink-800">{t('prep.sections.reason')}</h4>
              <ul>
                <Item item={content.reason} />
              </ul>
            </section>
          ) : null}
          {SECTIONS.map((section) =>
            content[section].length ? (
              <section key={section}>
                <h4 className="mb-2 font-semibold text-ink-800">{t(`prep.sections.${section}`)}</h4>
                <ul className="flex flex-col gap-2">
                  {content[section].map((item) => (
                    <Item key={item.id} item={item} />
                  ))}
                </ul>
              </section>
            ) : null,
          )}
        </div>
      )}
    </article>
  );
}
