import { Check, CircleQuestionMark, X } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/components/ui';

export interface TriStateValueProps {
  /** Directory booleans: `null` means unknown and is never shown as "Non". */
  value: boolean | null;
  className?: string;
}

/** Oui / Non / "Information non disponible" with an icon (never colour alone). */
export function TriStateValue({ value, className }: TriStateValueProps) {
  const { t } = useTranslation();
  if (value === null) {
    return (
      <span className={cn('inline-flex items-center gap-1 text-ink-600 italic', className)}>
        <CircleQuestionMark aria-hidden className="size-4 shrink-0" />
        {t('ui.notAvailable')}
      </span>
    );
  }
  return value ? (
    <span className={cn('inline-flex items-center gap-1 text-success-700', className)}>
      <Check aria-hidden className="size-4 shrink-0" />
      {t('ui.yes')}
    </span>
  ) : (
    <span className={cn('inline-flex items-center gap-1 text-ink-700', className)}>
      <X aria-hidden className="size-4 shrink-0" />
      {t('ui.no')}
    </span>
  );
}

/** Text value of the directory, or "Information non disponible" when it is missing. */
export function TextOrUnknown({ value }: { value: string | null | undefined }) {
  const { t } = useTranslation();
  if (value === null || value === undefined || value.trim() === '') {
    return <span className="text-ink-600 italic">{t('ui.notAvailable')}</span>;
  }
  return <>{value}</>;
}
