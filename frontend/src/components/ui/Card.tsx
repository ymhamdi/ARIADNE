import type { ElementType, HTMLAttributes, ReactNode } from 'react';

import { cn } from './cn';

const paddings = { none: '', sm: 'p-4', md: 'p-5 sm:p-6', lg: 'p-6 sm:p-8' } as const;
const tones = {
  default: 'border-ink-200 bg-white',
  muted: 'border-ink-200 bg-ink-50',
  brand: 'border-brand-100 bg-brand-50',
} as const;

export interface CardProps extends HTMLAttributes<HTMLElement> {
  as?: 'div' | 'section' | 'article' | 'li' | 'aside';
  padding?: keyof typeof paddings;
  tone?: keyof typeof tones;
}

export function Card({
  as = 'div',
  padding = 'md',
  tone = 'default',
  className,
  ...rest
}: CardProps) {
  const Component: ElementType = as;
  return (
    <Component
      className={cn('rounded-xl border shadow-card', tones[tone], paddings[padding], className)}
      {...rest}
    />
  );
}

export interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  /** Buttons or links aligned to the end of the header. */
  actions?: ReactNode;
  icon?: ReactNode;
  titleAs?: 'h2' | 'h3' | 'h4';
  titleId?: string;
  className?: string;
}

export function CardHeader({
  title,
  description,
  actions,
  icon,
  titleAs: Title = 'h2',
  titleId,
  className,
}: CardHeaderProps) {
  return (
    <div className={cn('mb-4 flex flex-wrap items-start justify-between gap-3', className)}>
      <div className="flex min-w-0 items-start gap-3">
        {icon ? <div className="shrink-0">{icon}</div> : null}
        <div className="min-w-0">
          <Title id={titleId} className="text-base font-semibold text-ink-900 sm:text-lg">
            {title}
          </Title>
          {description ? <p className="mt-1 text-sm text-ink-600">{description}</p> : null}
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}
