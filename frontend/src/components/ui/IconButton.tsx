import type { LucideIcon } from 'lucide-react';
import type { ComponentPropsWithRef } from 'react';

import { cn } from './cn';

export type IconButtonVariant = 'ghost' | 'secondary' | 'primary' | 'danger' | 'onDark';

const variants: Record<IconButtonVariant, string> = {
  ghost: 'text-ink-600 hover:bg-ink-100 hover:text-ink-900',
  secondary: 'bg-white text-ink-700 ring-1 ring-inset ring-ink-300 hover:bg-ink-50',
  primary: 'bg-brand-600 text-white hover:bg-brand-700',
  danger: 'text-danger hover:bg-danger-50',
  onDark: 'text-white/85 hover:bg-white/10 hover:text-white',
};

const sizes = {
  sm: 'size-9 pointer-coarse:size-11 [&_svg]:size-4',
  md: 'size-11 [&_svg]:size-5',
} as const;

export interface IconButtonProps extends Omit<ComponentPropsWithRef<'button'>, 'children'> {
  icon: LucideIcon;
  /** Required accessible name (also shown as a tooltip). */
  label: string;
  variant?: IconButtonVariant;
  size?: keyof typeof sizes;
}

export function IconButton({
  icon: Icon,
  label,
  variant = 'ghost',
  size = 'md',
  className,
  type = 'button',
  title,
  ...rest
}: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={title ?? label}
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-lg transition-colors',
        'disabled:cursor-not-allowed disabled:opacity-50',
        variants[variant],
        sizes[size],
        className,
      )}
      {...rest}
    >
      <Icon aria-hidden />
    </button>
  );
}
