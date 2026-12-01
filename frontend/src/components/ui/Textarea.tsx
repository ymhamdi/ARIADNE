import type { ComponentPropsWithRef } from 'react';

import { cn, controlClasses } from './cn';
import { useControlProps } from './formFieldContext';

export interface TextareaProps extends ComponentPropsWithRef<'textarea'> {
  invalid?: boolean;
}

export function Textarea({
  className,
  invalid,
  id,
  required,
  rows = 4,
  'aria-describedby': describedBy,
  ...rest
}: TextareaProps) {
  const control = useControlProps({ id, invalid, required, 'aria-describedby': describedBy });
  return (
    <textarea
      rows={rows}
      className={cn(controlClasses, 'resize-y leading-relaxed', className)}
      {...control}
      {...rest}
    />
  );
}
