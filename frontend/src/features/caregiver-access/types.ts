/**
 * Caregiver access DTO mirrors (Member 3).
 *
 * - `AccessGrantDTO` mirrors Member 1's `backend/app/security/schemas.py` (implemented on `dev`).
 * - `AccessEventDTO` mirrors Member 1's `AuditEventDTO` from `GET /patients/{id}/access-history`.
 * - Invitation shapes mirror Member 2's `backend/app/modules/caregivers/schemas.py`.
 * - `CaregiverPatientLinkDTO` is the view model of `GET /caregivers/patients`. The backend sends
 *   initials only, so the live adapter builds `patient_display_name` from them.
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

/** Body of `POST /patients/{patient_id}/caregivers/invitations`. */
export interface CaregiverInvitationCreate {
  invited_contact: string;
  requested_actions: string[];
  requested_categories: DataCategory[];
  valid_until: string;
}

/** The invitation record. It never contains the one-time code. */
export interface CaregiverInvitationDTO {
  id: string;
  patient_id: string;
  invited_contact: string;
  requested_actions: string[];
  requested_categories: DataCategory[];
  /** When the access itself ends. */
  valid_until: string | null;
  /** Last moment the invitation code can be used. */
  expires_at: string;
  status: "pending" | "accepted" | "expired" | "revoked";
  created_at: string;
}

/** Response of the invitation endpoint: the one-time code is returned here and never again. */
export interface CaregiverInvitationCreatedDTO {
  invitation: CaregiverInvitationDTO;
  invitation_token: string;
}

/** One entry of `GET /caregivers/patients`: only grants that are active now, initials only. */
export interface CaregiverPatientLinkResponse {
  grant_id: string;
  patient_id: string;
  patient_initials: string | null;
  relationship_label: string | null;
  permitted_actions: string[];
  data_categories: DataCategory[];
  valid_until: string | null;
}

/** What a signed-in caregiver sees about each person who shared access with them. */
export interface CaregiverPatientLinkDTO {
  grant_id: string;
  patient_id: string;
  patient_display_name: string;
  permitted_actions: string[];
  data_categories: DataCategory[];
  valid_until: string | null;
}
