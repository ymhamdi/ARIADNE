import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from './cn';

export type StatTone = 'brand' | 'info' | 'success' | 'warning' | 'danger' | 'ai' | 'neutral';

const iconTones: Record<StatTone, string> = {
  brand: 'bg-brand-50 text-brand-700',
  info: 'bg-info-50 text-info',
  success: 'bg-success-50 text-success',
  warning: 'bg-warning-50 text-warning',
  danger: 'bg-danger-50 text-danger',
  ai: 'bg-ai-50 text-ai',
  neutral: 'bg-ink-100 text-ink-700',
};

export interface StatCardProps {
  label: ReactNode;
  value: ReactNode;
  icon?: LucideIcon;
  /** Context under the value (e.g. "dont 3 en attente"). */
  hint?: ReactNode;
  tone?: StatTone;
  className?: string;
}

export function StatCard({
  label,
  value,
  icon: Icon,
  hint,
  tone = 'brand',
  className,
}: StatCardProps) {
  return (
    <div
      className={cn(
        'flex items-start gap-4 rounded-xl border border-ink-200 bg-white p-5 shadow-card',
        className,
      )}
    >
      {Icon ? (
        <span
          aria-hidden
          className={cn(
            'flex size-11 shrink-0 items-center justify-center rounded-lg',
            iconTones[tone],
          )}
        >
          <Icon className="size-5" />
        </span>
      ) : null}
      <div className="min-w-0">
        <p className="text-sm font-medium text-ink-600">{label}</p>
        <p className="mt-1 text-3xl font-semibold tracking-tight text-ink-900 tabular-nums">
          {value}
        </p>
        {hint ? <p className="mt-1 text-sm text-ink-600">{hint}</p> : null}
      </div>
    </div>
  );
}
