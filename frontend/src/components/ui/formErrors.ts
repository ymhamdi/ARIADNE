import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { toApiError } from '@/services/http';

/**
 * Copies the server's 422 `validation_error` details (`[{field, message}]`) onto React Hook Form
 * fields. Only the listed form fields are used; `mapField` translates server names to form names
 * (e.g. "patient_profile.city" → "city"). Returns true when at least one error was applied — if
 * not, show `toApiError(error).message` in an Alert.
 */
export function applyApiFieldErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly Path<T>[],
  mapField: (serverField: string) => string = (field) => field,
): boolean {
  const known = new Set<string>(fields);
  let applied = false;
  for (const { field, message } of toApiError(error).fieldErrors) {
    const name = mapField(field);
    if (known.has(name)) {
      setError(name as Path<T>, { type: 'server', message });
      applied = true;
    }
  }
  return applied;
}
