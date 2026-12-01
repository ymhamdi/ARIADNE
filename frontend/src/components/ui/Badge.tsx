import type { LucideIcon } from 'lucide-react';
import type { HTMLAttributes } from 'react';

import { cn } from './cn';

export type BadgeTone =
  'neutral' | 'brand' | 'info' | 'success' | 'warning' | 'danger' | 'ai' | 'synthetic';

const tones: Record<BadgeTone, string> = {
  neutral: 'border-ink-200 bg-ink-100 text-ink-700',
  brand: 'border-brand-200 bg-brand-50 text-brand-700',
  info: 'border-info-100 bg-info-50 text-info-700',
  success: 'border-success-100 bg-success-50 text-success-700',
  warning: 'border-warning-100 bg-warning-50 text-warning-700',
  danger: 'border-danger-100 bg-danger-50 text-danger-700',
  ai: 'border-ai-100 bg-ai-50 text-ai-700',
  synthetic: 'border-dashed border-synthetic bg-synthetic-50 text-synthetic-800',
};

const sizes = {
  sm: 'gap-1 px-2 py-0.5 text-xs [&_svg]:size-3.5',
  md: 'gap-1.5 px-2.5 py-1 text-sm [&_svg]:size-4',
} as const;

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  icon?: LucideIcon;
  size?: keyof typeof sizes;
}

/** Status label. Always pair colour with text (and ideally an icon): never colour only. */
export function Badge({
  tone = 'neutral',
  icon: Icon,
  size = 'sm',
  className,
  children,
  ...rest
}: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex max-w-full items-center rounded-full border font-medium leading-tight',
        tones[tone],
        sizes[size],
        className,
      )}
      {...rest}
    >
      {Icon ? <Icon aria-hidden className="shrink-0" /> : null}
      <span className="min-w-0">{children}</span>
    </span>
  );
}
