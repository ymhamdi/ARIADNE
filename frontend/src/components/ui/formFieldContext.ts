import { createContext, useContext } from 'react';

export interface FormFieldContextValue {
  /** id of the control (the label's htmlFor). */
  id: string;
  /** Space-separated ids of the hint and error, for aria-describedby. */
  describedBy?: string;
  invalid: boolean;
  required: boolean;
}

export const FormFieldContext = createContext<FormFieldContextValue | null>(null);

/** Read by Input / Textarea / Select / PasswordInput to wire id, aria-describedby, aria-invalid. */
export function useFormField(): FormFieldContextValue | null {
  return useContext(FormFieldContext);
}

/** Merges FormField context into a control's props (explicit props win). */
export function useControlProps(props: {
  id?: string;
  invalid?: boolean;
  required?: boolean;
  'aria-describedby'?: string;
}) {
  const field = useFormField();
  const invalid = props.invalid ?? field?.invalid ?? false;
  const required = props.required ?? field?.required ?? false;
  return {
    id: props.id ?? field?.id,
    'aria-describedby': props['aria-describedby'] ?? field?.describedBy,
    'aria-invalid': invalid || undefined,
    'aria-required': required || undefined,
  };
}
