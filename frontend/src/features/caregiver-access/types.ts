/**
 * Caregiver access DTO mirrors (Member 3).
 *
 * - `AccessGrantDTO` mirrors Member 1's `backend/app/security/schemas.py` (implemented on `dev`).
 * - `AccessEventDTO` mirrors Member 1's `AuditEventDTO` from `GET /patients/{id}/access-history`.
 * - Invitation shapes are PROVISIONAL: Member 2's `caregivers` module is not built yet. Field
 *   names follow `CaregiverInvitation` in docs/contracts/data-dictionary.md §5 (A3).
 * - `CaregiverPatientLinkDTO` is PROVISIONAL and has no endpoint yet (D2).
 */
import type { AccessPurpose, ActorRole, DataCategory, GrantType } from "@/lib/types/contracts";

export type GrantStatus = "active" | "expired" | "revoked";

export interface AccessGrantDTO {
  id: string;
  patient_id: string;
  grantee_user_id: string | null;
  grantee_org_id: string | null;
  grant_type: GrantType;
  permitted_actions: string[];
  data_categories: DataCategory[];
  purpose: AccessPurpose;
  valid_from: string;
  valid_until: string | null;
  status: GrantStatus;
  created_by_user_id: string;
  created_at: string;
  revoked_at?: string | null;
}

export interface AccessEventDTO {
  id: string;
  actor_user_id: string | null;
  actor_role: ActorRole | string | null;
  organization_id: string | null;
  patient_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  purpose: string | null;
  outcome: string;
  request_id: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

/** PROVISIONAL body of `POST /patients/{patient_id}/caregivers/invitations` (A3). */
export interface CaregiverInvitationCreate {
  invited_contact: string;
  requested_actions: string[];
  requested_categories: DataCategory[];
  valid_until: string;
}

/** PROVISIONAL response of the invitation endpoint (A3). */
export interface CaregiverInvitationDTO {
  id: string;
  patient_id: string;
  invited_contact: string;
  requested_actions: string[];
  requested_categories: DataCategory[];
  valid_until: string;
  status: "pending" | "accepted" | "expired" | "revoked";
  created_at: string;
}

/**
 * PROVISIONAL (D2): what a signed-in caregiver needs to know about each patient who shared
 * access with them. No endpoint returns this yet.
 */
export interface CaregiverPatientLinkDTO {
  grant_id: string;
  patient_id: string;
  patient_display_name: string;
  permitted_actions: string[];
  data_categories: DataCategory[];
  valid_until: string | null;
}
