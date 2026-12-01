import { ChevronDown } from 'lucide-react';
import type { ComponentPropsWithRef } from 'react';

import { cn, controlClasses } from './cn';
import { useControlProps } from './formFieldContext';

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends ComponentPropsWithRef<'select'> {
  invalid?: boolean;
  options?: readonly SelectOption[];
  /** First empty option (value ""), e.g. "Choisissez une spécialité". */
  placeholder?: string;
}

/** Native select (accessible on every device) with the kit's look. */
export function Select({
  className,
  invalid,
  id,
  required,
  options,
  placeholder,
  children,
  'aria-describedby': describedBy,
  ...rest
}: SelectProps) {
  const control = useControlProps({ id, invalid, required, 'aria-describedby': describedBy });
  return (
    <div className="relative">
      <select
        className={cn(controlClasses, 'cursor-pointer appearance-none pe-10', className)}
        {...control}
        {...rest}
      >
        {placeholder !== undefined ? <option value="">{placeholder}</option> : null}
        {options?.map((option) => (
          <option key={option.value} value={option.value} disabled={option.disabled}>
            {option.label}
          </option>
        ))}
        {children}
      </select>
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute end-3 top-1/2 size-4 -translate-y-1/2 text-ink-500"
      />
    </div>
  );
}
