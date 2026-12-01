import { Eye, EyeOff } from 'lucide-react';
import { useState, type ComponentPropsWithRef } from 'react';
import { useTranslation } from 'react-i18next';

import { cn, controlClasses } from './cn';
import { useControlProps } from './formFieldContext';

export interface InputProps extends ComponentPropsWithRef<'input'> {
  /** Forces the invalid style (otherwise taken from the surrounding FormField's error). */
  invalid?: boolean;
}

/** Text input. Works with `register()` from React Hook Form (ref is a regular prop in React 19). */
export function Input({
  className,
  invalid,
  id,
  required,
  'aria-describedby': describedBy,
  ...rest
}: InputProps) {
  const control = useControlProps({ id, invalid, required, 'aria-describedby': describedBy });
  return <input className={cn(controlClasses, className)} {...control} {...rest} />;
}

export type PasswordInputProps = Omit<InputProps, 'type'>;

/** Password input with a show / hide toggle button. */
export function PasswordInput({ className, ...rest }: PasswordInputProps) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  const label = visible ? t('actions.hidePassword') : t('actions.showPassword');
  return (
    <div className="relative">
      <Input
        type={visible ? 'text' : 'password'}
        className={cn('pe-12', className)}
        spellCheck={false}
        autoCapitalize="none"
        {...rest}
      />
      <button
        type="button"
        onClick={() => setVisible((value) => !value)}
        aria-label={label}
        aria-pressed={visible}
        title={label}
        className="absolute inset-y-0 end-0 inline-flex w-11 items-center justify-center rounded-e-lg text-ink-500 hover:text-ink-900"
      >
        <Icon aria-hidden className="size-5" />
      </button>
    </div>
  );
}
