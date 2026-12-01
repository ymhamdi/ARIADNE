import {
  CircleCheck,
  CircleExclamationPoint,
  Info,
  Siren,
  TriangleExclamationPoint,
  type LucideIcon,
} from 'lucide-react';
import type { HTMLAttributes, ReactNode } from 'react';

import { cn } from './cn';

export type AlertVariant = 'info' | 'success' | 'warning' | 'danger' | 'safety';

const styles: Record<AlertVariant, { box: string; icon: string; title: string; Icon: LucideIcon }> =
  {
    info: {
      box: 'border-info-100 bg-info-50',
      icon: 'text-info',
      title: 'text-info-700',
      Icon: Info,
    },
    success: {
      box: 'border-success-100 bg-success-50',
      icon: 'text-success',
      title: 'text-success-700',
      Icon: CircleCheck,
    },
    warning: {
      box: 'border-warning-100 bg-warning-50',
      icon: 'text-warning',
      title: 'text-warning-700',
      Icon: TriangleExclamationPoint,
    },
    danger: {
      box: 'border-danger-100 bg-danger-50',
      icon: 'text-danger',
      title: 'text-danger-700',
      Icon: CircleExclamationPoint,
    },
    safety: {
      box: 'border-danger-100 border-s-4 border-s-danger bg-danger-50',
      icon: 'text-danger',
      title: 'text-danger-700',
      Icon: Siren,
    },
  };

export interface AlertProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  variant?: AlertVariant;
  title?: ReactNode;
  /** Override the variant icon, or `null` to hide it. */
  icon?: LucideIcon | null;
  /** Buttons / links shown under the message. */
  actions?: ReactNode;
  /**
   * Announce the alert to screen readers when it appears (role="alert" for warning / danger /
   * safety, role="status" otherwise). Use it for messages that appear after an action.
   */
  live?: boolean;
}

export function Alert({
  variant = 'info',
  title,
  icon,
  actions,
  live = false,
  className,
  children,
  ...rest
}: AlertProps) {
  const style = styles[variant];
  const Icon = icon === null ? null : (icon ?? style.Icon);
  const role = live
    ? variant === 'info' || variant === 'success'
      ? 'status'
      : 'alert'
    : undefined;
  return (
    <div
      role={role}
      className={cn('flex gap-3 rounded-xl border p-4 text-sm text-ink-800', style.box, className)}
      {...rest}
    >
      {Icon ? <Icon aria-hidden className={cn('mt-0.5 size-5 shrink-0', style.icon)} /> : null}
      <div className="min-w-0 flex-1">
        {title ? <p className={cn('font-semibold', style.title)}>{title}</p> : null}
        {children ? <div className={cn(title && 'mt-1', 'leading-relaxed')}>{children}</div> : null}
        {actions ? <div className="mt-3 flex flex-wrap gap-2">{actions}</div> : null}
      </div>
    </div>
  );
}
