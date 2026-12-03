/**
 * Caregiver access adapters (Member 3).
 *
 * Patient side (`SharingApi`):
 * - GET    /patients/{id}/access-grants              Member 1, implemented on dev
 * - DELETE /patients/{id}/access-grants/{grant_id}   Member 1, implemented on dev
 * - GET    /patients/{id}/access-history             Member 1 (audit), implemented on dev
 * - POST   /patients/{id}/caregivers/invitations     Member 2; returns the one-time code once
 * - GET    /patients/{id}/caregivers/invitations     Member 2; pending ones, without their code
 * - DELETE /patients/{id}/caregivers/invitations/{invitation_id}   Member 2; withdraws a code
 *
 * Caregiver side (`CaregiverPortalApi`):
 * - GET    /caregivers/patients                      people whose access is active now
 * - POST   /caregivers/invitations/{code}/accept     creates the scoped access grant
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type {
  AccessEventDTO,
  AccessGrantDTO,
  CaregiverInvitationCreate,
  CaregiverInvitationCreatedDTO,
  CaregiverInvitationDTO,
  CaregiverPatientLinkDTO,
  CaregiverPatientLinkResponse,
} from "@/features/caregiver-access/types";

export interface SharingApi {
  readonly isMock: boolean;
  listGrants(patientId: string): Promise<AccessGrantDTO[]>;
  revokeGrant(patientId: string, grantId: string): Promise<AccessGrantDTO>;
  inviteCaregiver(patientId: string, body: CaregiverInvitationCreate): Promise<CaregiverInvitationCreatedDTO>;
  listPendingInvitations(patientId: string): Promise<CaregiverInvitationDTO[]>;
  cancelInvitation(patientId: string, invitationId: string): Promise<CaregiverInvitationDTO>;
  /** Latest access by other people and by the system; the patient's own visits are left out. */
  listAccessHistory(patientId: string, limit?: number): Promise<AccessEventDTO[]>;
}

export interface CaregiverPortalApi {
  readonly isMock: boolean;
  listMyPatients(): Promise<CaregiverPatientLinkDTO[]>;
  acceptInvitation(code: string): Promise<void>;
}

export function createLiveSharingApi(ctx: ApiClientContext): SharingApi {
  return {
    isMock: false,
    listGrants(patientId) {
      return apiRequest<AccessGrantDTO[]>(patientPath(patientId, "access-grants"), { method: "GET" }, ctx);
    },
    revokeGrant(patientId, grantId) {
      return apiRequest<AccessGrantDTO>(
        `${patientPath(patientId, "access-grants")}/${encodeURIComponent(grantId)}`,
        { method: "DELETE" },
        ctx,
      );
    },
    inviteCaregiver(patientId, body) {
      return apiRequest<CaregiverInvitationCreatedDTO>(
        patientPath(patientId, "caregivers/invitations"),
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
    listPendingInvitations(patientId) {
      return apiRequest<CaregiverInvitationDTO[]>(
        `${patientPath(patientId, "caregivers/invitations")}?status=pending`,
        { method: "GET" },
        ctx,
      );
    },
    cancelInvitation(patientId, invitationId) {
      return apiRequest<CaregiverInvitationDTO>(
        `${patientPath(patientId, "caregivers/invitations")}/${encodeURIComponent(invitationId)}`,
        { method: "DELETE" },
        ctx,
      );
    },
    async listAccessHistory(patientId, limit = 20) {
      const body = await apiRequest<PaginatedResponse<AccessEventDTO>>(
        `${patientPath(patientId, "access-history")}?limit=${limit}&exclude_own=true`,
        { method: "GET" },
        ctx,
      );
      return body.items;
    },
  };
}

export function createLiveCaregiverPortalApi(ctx: ApiClientContext): CaregiverPortalApi {
  return {
    isMock: false,
    async listMyPatients() {
      const links = await apiRequest<CaregiverPatientLinkResponse[]>(
        "/caregivers/patients",
        { method: "GET" },
        ctx,
      );
      return links.map(({ patient_initials, relationship_label, ...link }) => ({
        ...link,
        patient_display_name:
          [patient_initials, relationship_label && `(${relationship_label})`].filter(Boolean).join(" ") ||
          "Person you help",
      }));
    },
    async acceptInvitation(code) {
      await apiRequest<unknown>(
        `/caregivers/invitations/${encodeURIComponent(code)}/accept`,
        { method: "POST" },
        ctx,
      );
    },
  };
}
