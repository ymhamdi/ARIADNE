import { useMemo } from 'react';

import { useSpecialties } from '@/services/api/directory';

/** Specialty code → French name (falls back to the code while the list loads). */
export function useSpecialtyName(): (code: string | null | undefined) => string | null {
  const specialties = useSpecialties({ staleTime: 60 * 60 * 1000 });
  return useMemo(() => {
    const names = new Map((specialties.data ?? []).map((s) => [s.code, s.name_fr]));
    return (code) => (code ? (names.get(code) ?? code) : null);
  }, [specialties.data]);
}
