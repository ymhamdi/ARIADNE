import { Inbox, type LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from './cn';

export interface EmptyStateProps {
  title: ReactNode;
  description?: ReactNode;
  icon?: LucideIcon;
  /** Real next step (e.g. a ButtonLink to the creation page). */
  action?: ReactNode;
  /** Smaller variant for use inside cards. */
  compact?: boolean;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon: Icon = Inbox,
  action,
  compact = false,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center text-center',
        compact
          ? 'rounded-xl border border-dashed border-ink-300 px-4 py-8'
          : 'rounded-2xl border border-dashed border-ink-300 bg-white px-6 py-12 sm:py-16',
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          'flex items-center justify-center rounded-full bg-brand-50 text-brand-600',
          compact ? 'mb-3 size-10' : 'mb-4 size-14',
        )}
      >
        <Icon className={compact ? 'size-5' : 'size-7'} />
      </span>
      <p className={cn('font-semibold text-ink-900', compact ? 'text-sm' : 'text-lg')}>{title}</p>
      {description ? (
        <p className={cn('mt-1 max-w-md text-ink-600', compact ? 'text-sm' : 'text-base')}>
          {description}
        </p>
      ) : null}
      {action ? <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  );
}
