import { LoaderCircle, type LucideIcon } from 'lucide-react';
import type { ComponentPropsWithRef, ReactNode } from 'react';
import { Link, type LinkProps } from 'react-router';

import { cn } from './cn';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
export type ButtonSize = 'sm' | 'md' | 'lg';

const variants: Record<ButtonVariant, string> = {
  primary: 'bg-brand-600 text-white shadow-xs hover:bg-brand-700 active:bg-brand-800',
  secondary:
    'bg-white text-brand-700 shadow-xs ring-1 ring-inset ring-ink-300 hover:bg-brand-50 hover:ring-brand-200',
  ghost: 'bg-transparent text-brand-700 hover:bg-brand-50 active:bg-brand-100',
  danger: 'bg-danger text-white shadow-xs hover:bg-danger-700',
};

const sizes: Record<ButtonSize, string> = {
  sm: 'h-9 gap-1.5 px-3 text-sm pointer-coarse:h-11',
  md: 'h-11 gap-2 px-4 text-[0.9375rem]',
  lg: 'h-12 gap-2 px-6 text-base',
};

const iconSizes: Record<ButtonSize, string> = { sm: 'size-4', md: 'size-[1.125rem]', lg: 'size-5' };

export interface ButtonStyleOptions {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

/** Button look for other elements (e.g. an `<a href="tel:190">`). */
export function buttonClasses({
  variant = 'primary',
  size = 'md',
  fullWidth = false,
}: ButtonStyleOptions = {}): string {
  return cn(
    'inline-flex shrink-0 items-center justify-center rounded-lg font-semibold whitespace-nowrap',
    'transition-colors duration-150 select-none',
    'disabled:cursor-not-allowed disabled:opacity-55 aria-disabled:cursor-not-allowed aria-disabled:opacity-55',
    variants[variant],
    sizes[size],
    fullWidth && 'w-full',
  );
}

interface ContentProps {
  size: ButtonSize;
  loading?: boolean;
  leftIcon?: LucideIcon;
  rightIcon?: LucideIcon;
  children?: ReactNode;
}

function ButtonContent({
  size,
  loading,
  leftIcon: Left,
  rightIcon: Right,
  children,
}: ContentProps) {
  const iconClass = cn('shrink-0', iconSizes[size]);
  return (
    <>
      {loading ? (
        <LoaderCircle aria-hidden className={cn(iconClass, 'motion-safe:animate-spin')} />
      ) : Left ? (
        <Left aria-hidden className={iconClass} />
      ) : null}
      {children}
      {Right && !loading ? <Right aria-hidden className={iconClass} /> : null}
    </>
  );
}

export interface ButtonProps extends ComponentPropsWithRef<'button'>, ButtonStyleOptions {
  /** Shows a spinner, sets aria-busy and disables the button. */
  loading?: boolean;
  leftIcon?: LucideIcon;
  rightIcon?: LucideIcon;
}

/** `type` defaults to "button": pass `type="submit"` for form submission. */
export function Button({
  variant = 'primary',
  size = 'md',
  fullWidth,
  loading = false,
  leftIcon,
  rightIcon,
  className,
  children,
  disabled,
  type = 'button',
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(buttonClasses({ variant, size, fullWidth }), className)}
      {...rest}
    >
      <ButtonContent size={size} loading={loading} leftIcon={leftIcon} rightIcon={rightIcon}>
        {children}
      </ButtonContent>
    </button>
  );
}

export interface ButtonLinkProps extends LinkProps, ButtonStyleOptions {
  leftIcon?: LucideIcon;
  rightIcon?: LucideIcon;
}

/** A react-router link styled as a button (navigation, not an action). */
export function ButtonLink({
  variant = 'primary',
  size = 'md',
  fullWidth,
  leftIcon,
  rightIcon,
  className,
  children,
  ...rest
}: ButtonLinkProps) {
  return (
    <Link className={cn(buttonClasses({ variant, size, fullWidth }), className)} {...rest}>
      <ButtonContent size={size} leftIcon={leftIcon} rightIcon={rightIcon}>
        {children}
      </ButtonContent>
    </Link>
  );
}
