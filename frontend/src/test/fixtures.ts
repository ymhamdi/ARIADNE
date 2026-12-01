import type { Role, UserOut } from '@/types/api';

/** Synthetic users for tests (fictional names, @example.com addresses). */
export function makeUser(overrides: Partial<UserOut> = {}): UserOut {
  const role: Role = overrides.role ?? 'patient';
  return {
    id: 1,
    email: `${role}.test@example.com`,
    full_name: 'Patient Test',
    role,
    is_active: true,
    phone: null,
    preferred_language: 'fr',
    created_at: '2026-11-01T09:00:00+00:00',
    last_login_at: null,
    patient_profile:
      role === 'patient'
        ? { birth_year: 1990, governorate: 'Tunis', city: 'Tunis', accessibility_needs: [] }
        : null,
    doctor_profile:
      role === 'doctor'
        ? {
            specialty_code: 'cardiology',
            specialty_name: 'Cardiologie',
            license_number: null,
            verification_status: 'pending',
            verified_at: null,
            practice_center_id: null,
            practice_center_name: null,
          }
        : null,
    ...overrides,
  };
}
