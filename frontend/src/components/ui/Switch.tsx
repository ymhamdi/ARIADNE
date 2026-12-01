import { useId, type ComponentPropsWithRef, type ReactNode } from 'react';

import { cn } from './cn';

export interface SwitchProps extends Omit<ComponentPropsWithRef<'input'>, 'type' | 'role'> {
  label: ReactNode;
  description?: ReactNode;
}

/**
 * On / off toggle: a native checkbox with role="switch" (works with `register()` and
 * `checked` / `onChange`), drawn as a track + thumb.
 */
export function Switch({ label, description, id, className, disabled, ...rest }: SwitchProps) {
  const generatedId = useId();
  const inputId = id ?? `switch-${generatedId}`;
  const descriptionId = description ? `${inputId}-description` : undefined;
  return (
    <label
      htmlFor={inputId}
      className={cn(
        'flex min-h-11 items-center justify-between gap-4 py-2',
        disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer',
        className,
      )}
    >
      <span className="min-w-0">
        <span className="block text-sm font-medium text-ink-900">{label}</span>
        {description ? (
          <span id={descriptionId} className="mt-0.5 block text-sm text-ink-600">
            {description}
          </span>
        ) : null}
      </span>
      <span className="relative inline-flex shrink-0">
        <input
          id={inputId}
          type="checkbox"
          role="switch"
          disabled={disabled}
          aria-describedby={descriptionId}
          className="peer sr-only"
          {...rest}
        />
        <span
          aria-hidden
          className={cn(
            'relative h-6 w-11 rounded-full bg-ink-400 transition-colors peer-checked:bg-brand-600',
            'peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-brand-600',
            'after:absolute after:start-0.5 after:top-0.5 after:size-5 after:rounded-full after:bg-white after:shadow-xs after:transition-transform',
            'peer-checked:after:translate-x-5 rtl:peer-checked:after:-translate-x-5',
          )}
        />
      </span>
    </label>
  );
}
