import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { Spinner } from './Spinner';

export interface LoadingStateProps {
  /** Defaults to "Chargement…". */
  label?: string;
  /** Centres the indicator in the whole viewport (app start, session check). */
  fullPage?: boolean;
  className?: string;
}

/** Spinner + text in a polite live region. */
export function LoadingState({ label, fullPage = false, className }: LoadingStateProps) {
  const { t } = useTranslation();
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        'flex items-center justify-center gap-3 text-sm font-medium text-ink-600',
        fullPage ? 'min-h-dvh' : 'py-12',
        className,
      )}
    >
      <Spinner size="md" className="text-brand-600" />
      <span>{label ?? t('ui.loading')}</span>
    </div>
  );
}
