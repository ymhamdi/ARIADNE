import { Info, Phone, Stethoscope } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Alert, Button, buttonClasses, SyntheticDataBadge } from '@/components/ui';
import type { Notice } from '@/types/api';

export interface NoticeListProps {
  notices: readonly Notice[];
  /** Runs the generic first-line search (general practice) — shown on `first_line_suggestion`. */
  onFirstLineSearch?: () => void;
  firstLineLocation?: string | null;
  pending?: boolean;
}

/** Safety notices (fixed message + 190 SAMU), always first and prominent. */
export function SafetyNotices({ notices }: { notices: readonly Notice[] }) {
  const { t } = useTranslation('navigator');
  const safety = notices.filter((notice) => notice.level === 'safety');
  if (safety.length === 0) return null;
  return (
    <div className="flex flex-col gap-3">
      {safety.map((notice) => (
        <Alert
          key={notice.code}
          variant="safety"
          live
          title={t('common:safety.title')}
          data-notice={notice.code}
          actions={
            <a href="tel:190" className={buttonClasses({ variant: 'danger', size: 'sm' })}>
              <Phone aria-hidden className="size-4" />
              {t('notices.call190')}
            </a>
          }
        >
          {notice.message}
        </Alert>
      ))}
    </div>
  );
}

/** Warning and information notices of a navigator response (safety ones are rendered apart). */
export function NoticeList({
  notices,
  onFirstLineSearch,
  firstLineLocation,
  pending = false,
}: NoticeListProps) {
  const { t } = useTranslation('navigator');
  const warnings = notices.filter((notice) => notice.level === 'warning');
  const infos = notices.filter((notice) => notice.level === 'info');
  if (warnings.length === 0 && infos.length === 0) return null;

  const firstLineAction = (notice: Notice) =>
    notice.code === 'first_line_suggestion' && onFirstLineSearch ? (
      <Button
        variant="secondary"
        size="sm"
        leftIcon={Stethoscope}
        loading={pending}
        onClick={onFirstLineSearch}
        className="mt-2"
      >
        {firstLineLocation
          ? t('notices.firstLineActionAt', { location: firstLineLocation })
          : t('notices.firstLineAction')}
      </Button>
    ) : null;

  return (
    <section aria-label={t('notices.label')} className="flex flex-col gap-3">
      {warnings.map((notice) => (
        <Alert key={notice.code} variant="warning" data-notice={notice.code}>
          <p>{notice.message}</p>
          {firstLineAction(notice)}
        </Alert>
      ))}
      {infos.length > 0 ? (
        <ul className="flex flex-col gap-3 rounded-xl border border-info-100 bg-info-50 p-4">
          {infos.map((notice) => (
            <li
              key={notice.code}
              data-notice={notice.code}
              className="flex items-start gap-2.5 text-sm"
            >
              <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-info" />
              <div className="min-w-0 text-ink-900">
                {notice.code === 'synthetic_data' ? (
                  <SyntheticDataBadge className="me-2 align-middle" />
                ) : null}
                {notice.message}
                {firstLineAction(notice) ? <div>{firstLineAction(notice)}</div> : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
