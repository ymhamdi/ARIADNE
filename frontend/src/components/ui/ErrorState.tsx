import { CircleExclamationPoint, RefreshCw, WifiOff } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { toApiError } from '@/services/http';

import { Button } from './Button';
import { cn } from './cn';

export interface ErrorStateProps {
  /** Any thrown value (TanStack Query `error`, caught exception): normalised to an ApiError. */
  error?: unknown;
  title?: ReactNode;
  /** Overrides the error's message. */
  description?: ReactNode;
  /** Shows a "Réessayer" button (e.g. `() => query.refetch()`). */
  onRetry?: () => void;
  retrying?: boolean;
  compact?: boolean;
  className?: string;
}

/** Error view for async content; announced with role="alert". */
export function ErrorState({
  error,
  title,
  description,
  onRetry,
  retrying = false,
  compact = false,
  className,
}: ErrorStateProps) {
  const { t } = useTranslation();
  const apiError = error === undefined ? null : toApiError(error);
  const Icon = apiError?.isNetworkError ? WifiOff : CircleExclamationPoint;
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center rounded-2xl border border-danger-100 bg-danger-50 text-center',
        compact ? 'px-4 py-6' : 'px-6 py-10',
        className,
      )}
    >
      <span
        aria-hidden
        className="mb-3 flex size-12 items-center justify-center rounded-full bg-white text-danger"
      >
        <Icon className="size-6" />
      </span>
      <p className="text-base font-semibold text-ink-900">{title ?? t('errors.title')}</p>
      <p className="mt-1 max-w-lg text-sm text-ink-700">
        {description ?? apiError?.message ?? t('errors.generic')}
      </p>
      {apiError && apiError.code !== 'unknown_error' ? (
        <p className="mt-2 font-mono text-xs text-ink-600">
          {t('ui.errorCode', { code: apiError.code })}
        </p>
      ) : null}
      {onRetry ? (
        <Button
          variant="secondary"
          size="sm"
          leftIcon={RefreshCw}
          loading={retrying}
          onClick={onRetry}
          className="mt-4"
        >
          {t('actions.retry')}
        </Button>
      ) : null}
    </div>
  );
}
