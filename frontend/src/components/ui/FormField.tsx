import { CircleExclamationPoint } from 'lucide-react';
import { useId, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { FormFieldContext } from './formFieldContext';

function ErrorMessage({ id, children }: { id: string; children: ReactNode }) {
  return (
    <p id={id} className="flex items-start gap-1.5 text-sm font-medium text-danger">
      <CircleExclamationPoint aria-hidden className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </p>
  );
}

function RequiredMark() {
  const { t } = useTranslation();
  return (
    <span className="text-danger" title={t('ui.requiredMark')}>
      <span aria-hidden> *</span>
    </span>
  );
}

export interface FormFieldProps {
  label: ReactNode;
  /** Help text under the control (linked with aria-describedby). */
  hint?: ReactNode;
  /** Error message (e.g. `errors.email?.message`): sets aria-invalid on the control. */
  error?: string | null;
  required?: boolean;
  /** Shows "(facultatif)" after the label. */
  optional?: boolean;
  /** Control id; generated when omitted. */
  id?: string;
  /** Visually hide the label (it stays available to screen readers). */
  labelHidden?: boolean;
  className?: string;
  children: ReactNode;
}

/**
 * Label + control + hint + error with automatic wiring: an Input / Textarea / Select /
 * PasswordInput placed inside gets `id`, `aria-describedby`, `aria-invalid` and `aria-required`.
 *
 *   <FormField label="Adresse e-mail" error={errors.email?.message} required>
 *     <Input type="email" autoComplete="email" {...register('email')} />
 *   </FormField>
 */
export function FormField({
  label,
  hint,
  error,
  required = false,
  optional = false,
  id,
  labelHidden = false,
  className,
  children,
}: FormFieldProps) {
  const { t } = useTranslation();
  const generatedId = useId();
  const fieldId = id ?? `field-${generatedId}`;
  const hintId = hint ? `${fieldId}-hint` : undefined;
  const errorId = error ? `${fieldId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined;

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label
        htmlFor={fieldId}
        className={cn('text-sm font-medium text-ink-900', labelHidden && 'sr-only')}
      >
        {label}
        {required ? <RequiredMark /> : null}
        {optional ? <span className="font-normal text-ink-600"> ({t('ui.optional')})</span> : null}
      </label>
      <FormFieldContext.Provider
        value={{ id: fieldId, describedBy, invalid: Boolean(error), required }}
      >
        {children}
      </FormFieldContext.Provider>
      {hint ? (
        <p id={hintId} className="text-sm text-ink-600">
          {hint}
        </p>
      ) : null}
      {error && errorId ? <ErrorMessage id={errorId}>{error}</ErrorMessage> : null}
    </div>
  );
}

export interface FieldsetProps {
  legend: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  required?: boolean;
  /** Visually hide the legend. */
  legendHidden?: boolean;
  className?: string;
  children: ReactNode;
}

/** Groups related controls (checkbox groups, radio cards) under a legend. */
export function Fieldset({
  legend,
  hint,
  error,
  required = false,
  legendHidden = false,
  className,
  children,
}: FieldsetProps) {
  const generatedId = useId();
  const hintId = hint ? `fieldset-${generatedId}-hint` : undefined;
  const errorId = error ? `fieldset-${generatedId}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined;
  return (
    <fieldset
      aria-describedby={describedBy}
      aria-invalid={error ? true : undefined}
      className={cn('flex min-w-0 flex-col gap-2', className)}
    >
      <legend className={cn('text-sm font-medium text-ink-900', legendHidden && 'sr-only')}>
        {legend}
        {required ? <RequiredMark /> : null}
      </legend>
      {hint ? (
        <p id={hintId} className="-mt-1 text-sm text-ink-600">
          {hint}
        </p>
      ) : null}
      {children}
      {error && errorId ? <ErrorMessage id={errorId}>{error}</ErrorMessage> : null}
    </fieldset>
  );
}
