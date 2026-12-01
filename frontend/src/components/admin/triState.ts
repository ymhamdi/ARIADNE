import { z } from 'zod';

/** Select value of an attribute whose `null` means "unknown" ("Information non disponible"). */
export const triState = z.enum(['', 'true', 'false']);
export type TriState = z.infer<typeof triState>;

export function toTri(value: boolean | null | undefined): TriState {
  return value === true ? 'true' : value === false ? 'false' : '';
}

export function fromTri(value: TriState): boolean | null {
  return value === '' ? null : value === 'true';
}

/** Options with "unknown" first: never displayed or stored as "Non" by default. */
export function triOptions(t: (key: string) => string) {
  return [
    { value: '', label: t('common:ui.notAvailable') },
    { value: 'true', label: t('common:ui.yes') },
    { value: 'false', label: t('common:ui.no') },
  ];
}
