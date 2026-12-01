import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { formatDate, parseApiDate, type DateFormat } from './dateFormat';

export interface DateTextProps {
  value: string | Date | null | undefined;
  /** date "29 novembre 2026" · dateShort "29 nov. 2026" · datetime · time · relative "il y a 3 jours". */
  format?: DateFormat;
  /** Shown when the value is empty (default: "—" read as "Information non disponible"). */
  fallback?: ReactNode;
  className?: string;
}

/** `<time>` element formatted in the active language, time zone Africa/Tunis. */
export function DateText({ value, format = 'date', fallback, className }: DateTextProps) {
  const { t, i18n } = useTranslation();
  const date = parseApiDate(value);
  if (!date) {
    if (fallback !== undefined) return <>{fallback}</>;
    return (
      <span className={className}>
        <span aria-hidden>—</span>
        <span className="sr-only">{t('ui.notAvailable')}</span>
      </span>
    );
  }
  const machine = typeof value === 'string' ? value : date.toISOString();
  return (
    <time
      dateTime={machine}
      title={format === 'relative' ? formatDate(value, 'datetime', i18n.language) : undefined}
      className={className}
    >
      {formatDate(value, format, i18n.language)}
    </time>
  );
}
