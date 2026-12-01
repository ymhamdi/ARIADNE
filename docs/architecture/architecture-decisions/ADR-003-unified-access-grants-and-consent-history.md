# ADR-003: Unified Access Grants & Immutable Consent History

- **Status**: Accepted
- **Owner**: Member 1 (Platform & Integration Lead)
- **Date**: 2026-12-01

## Context

`WaselCare_Full_System_Architecture.md` defines overlapping authorization models in different sections:
- Section 4.1: `PatientAccessGrant` and `ConsentRecord`
- Section 4.7: `CaregiverGrant(patient_id, caregiver_user_id, permitted_actions, visible_data_categories, valid_from, valid_until, status)`
- Section 4.8: `ClaimAccessGrant`

Keeping separate enforcement tables creates high risk of security holes (e.g., revoking caregiver consent in one table while another endpoint checks a different table).

## Decision

1. **Single Runtime Authorization Grant Table (`iam.patient_access_grants`)**: Unify `PatientAccessGrant`, `CaregiverGrant`, and future `ClaimAccessGrant` into one policy-enforced table with:
   - `grant_id`, `patient_id`, `grantee_user_id` (nullable if org-scoped), `grantee_organization_id` (nullable)
   - `grant_type`: `caregiver_delegation | clinician_share | organization_share | claim_evidence`
   - `permitted_actions`: array of canonical actions (`view_summary`, `view_timeline`, `view_appointments`, `manage_reminders`, `view_discharge_checklist`, `upload_document`, etc.)
   - `data_categories`: array of `DataCategory` scopes (`profile`, `allergies`, `medications`, `documents`, `encounters`, `care_tasks`, `cancer`, `diabetes`)
   - `purpose`, `valid_from`, `valid_until`, `status` (`active | expired | revoked`)
2. **Append-Only Consent Audit Log (`iam.consent_records`)**: Every grant creation, scope edit, and revocation appends an immutable `ConsentRecord` capturing `decision` (`granted | modified | revoked`), `actor_id`, `created_at`, and snapshot of scopes. Previous decisions are never overwritten.
3. **Caregiver Onboarding (`caregivers.caregiver_invitations`)**: Invitation tokens, verification, and UI delegation live in `caregivers/`, which creates/revokes underlying `iam.patient_access_grants` through Member 1's `ConsentService` interface.
4. **Care Team Relationships (`iam.care_team_memberships`)**: Active clinical relationships (doctor/clinic assigned to patient) work alongside `PatientAccessGrant` in the unified `PolicyEngine`.
5. **Pharmacy Scoped Lookup**: Pharmacists verify a prescription via `prescription_id` + single-purpose `verification_code` without requiring a broad `PatientAccessGrant` (`ADR-004` / `pharmacy-workspace`).

## Consequences

- **Positive**: One authorization check (`PolicyEngine.authorize(...)`) protects every endpoint and AI retrieval query uniformly; revocation immediately terminates all caregiver/clinician share paths.
