import { DISPLAY_TIME_ZONE } from '@/components/ui';
import type { CarePlanOut, ReminderOut } from '@/types/api';

const inputFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: DISPLAY_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

/**
 * ISO datetime → "YYYY-MM-DDTHH:mm" in Tunisia time, for `<input type="datetime-local">`.
 * The API reads naive datetimes as Africa/Tunis local time, so the value can be sent back as is.
 */
export function toDateTimeInput(value: string | Date | null | undefined): string {
  if (!value) return '';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const parts: Record<string, string> = {};
  for (const part of inputFormatter.formatToParts(date)) parts[part.type] = part.value;
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

/** Today in Tunisia as "YYYY-MM-DD". */
export function todayInTunis(): string {
  return toDateTimeInput(new Date()).slice(0, 10);
}

export function isPast(value: string): boolean {
  const time = new Date(value).getTime();
  return !Number.isNaN(time) && time < Date.now();
}

export function isReminderOverdue(reminder: ReminderOut): boolean {
  return !reminder.is_done && isPast(reminder.remind_at);
}

/** Active follow-up whose planned date is before today. */
export function isFollowUpOverdue(plan: CarePlanOut): boolean {
  return (
    plan.status === 'active' && plan.follow_up_date !== null && plan.follow_up_date < todayInTunis()
  );
}

/** "Karim Ben Ali" → "Dr Karim Ben Ali" (names that already start with "Dr" are kept). */
export function doctorName(name: string | null | undefined): string {
  const value = (name ?? '').trim();
  if (!value) return '';
  return /^dr\.?\s/i.test(value) ? value : `Dr ${value}`;
}

/** Empty form strings → null (the API stores "no value" as null). */
export function orNull(value: string | null | undefined): string | null {
  const trimmed = (value ?? '').trim();
  return trimmed === '' ? null : trimmed;
}
