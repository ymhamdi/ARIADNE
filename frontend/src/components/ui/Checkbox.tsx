import { CircleExclamationPoint } from 'lucide-react';
import { useId, type ComponentPropsWithRef, type ReactNode } from 'react';

import { cn } from './cn';

export interface CheckboxProps extends Omit<ComponentPropsWithRef<'input'>, 'type'> {
  label: ReactNode;
  description?: ReactNode;
  /** Error message shown under the checkbox (e.g. a required acknowledgement). */
  error?: string | null;
}

/** Checkbox with a large clickable label (≥ 44 px row). Works with `register()`. */
export function Checkbox({
  label,
  description,
  error,
  id,
  className,
  'aria-describedby': describedBy,
  ...rest
}: CheckboxProps) {
  const generatedId = useId();
  const inputId = id ?? `checkbox-${generatedId}`;
  const descriptionId = description ? `${inputId}-description` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const ariaDescribedBy =
    [describedBy, descriptionId, errorId].filter(Boolean).join(' ') || undefined;

  return (
    <div className={cn('flex flex-col', className)}>
      <label
        htmlFor={inputId}
        className="flex min-h-11 cursor-pointer items-start gap-3 py-2 text-sm text-ink-900"
      >
        <input
          id={inputId}
          type="checkbox"
          aria-describedby={ariaDescribedBy}
          aria-invalid={error ? true : undefined}
          className={cn(
            'mt-0.5 size-5 shrink-0 cursor-pointer rounded accent-brand-600',
            error && 'outline-2 outline-offset-2 outline-danger',
          )}
          {...rest}
        />
        <span className="leading-relaxed">{label}</span>
      </label>
      {description ? (
        <p id={descriptionId} className="-mt-1 ps-8 text-sm text-ink-600">
          {description}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="flex items-start gap-1.5 ps-8 text-sm font-medium text-danger">
          <CircleExclamationPoint aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span>{error}</span>
        </p>
      ) : null}
    </div>
  );
}
