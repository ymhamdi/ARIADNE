import { localeFor } from '@/i18n';

/** All dates are displayed in Tunisia's time zone. */
export const DISPLAY_TIME_ZONE = 'Africa/Tunis';

export type DateFormat = 'date' | 'dateShort' | 'datetime' | 'time' | 'relative';

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

/** True for "YYYY-MM-DD" values (calendar dates: never shifted by a time zone). */
export function isDateOnly(value: unknown): value is string {
  return typeof value === 'string' && DATE_ONLY.test(value);
}

/** Parses API dates ("YYYY-MM-DD" or ISO-8601 with offset); null when empty or invalid. */
export function parseApiDate(value: string | Date | null | undefined): Date | null {
  if (value === null || value === undefined || value === '') return null;
  const date =
    value instanceof Date ? value : new Date(isDateOnly(value) ? `${value}T00:00:00Z` : value);
  return Number.isNaN(date.getTime()) ? null : date;
}

const OPTIONS: Record<Exclude<DateFormat, 'relative'>, Intl.DateTimeFormatOptions> = {
  date: { dateStyle: 'long' },
  dateShort: { dateStyle: 'medium' },
  datetime: { dateStyle: 'long', timeStyle: 'short' },
  time: { timeStyle: 'short' },
};

const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 365 * 24 * 3600],
  ['month', 30 * 24 * 3600],
  ['week', 7 * 24 * 3600],
  ['day', 24 * 3600],
  ['hour', 3600],
  ['minute', 60],
];

/**
 * Formats an API date for display (locale of the active language, fr-FR by default, time zone
 * Africa/Tunis). Returns "" for empty or invalid values.
 */
export function formatDate(
  value: string | Date | null | undefined,
  format: DateFormat = 'date',
  language?: string,
): string {
  const date = parseApiDate(value);
  if (!date) return '';
  const locale = localeFor(language);
  if (format === 'relative') {
    const seconds = (date.getTime() - Date.now()) / 1000;
    const formatter = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
    for (const [unit, size] of RELATIVE_UNITS) {
      if (Math.abs(seconds) >= size) return formatter.format(Math.round(seconds / size), unit);
    }
    return formatter.format(0, 'minute');
  }
  const timeZone = isDateOnly(value) ? 'UTC' : DISPLAY_TIME_ZONE;
  const options =
    isDateOnly(value) && format !== 'date' && format !== 'dateShort'
      ? OPTIONS.date
      : OPTIONS[format];
  return new Intl.DateTimeFormat(locale, { ...options, timeZone }).format(date);
}
