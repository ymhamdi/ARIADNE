/**
 * Caregiver access adapters (Member 3).
 *
 * Patient side (`SharingApi`):
 * - GET    /patients/{id}/access-grants              Member 1, implemented on dev
 * - DELETE /patients/{id}/access-grants/{grant_id}   Member 1, implemented on dev
 * - GET    /patients/{id}/access-history             Member 1 (audit), implemented on dev
 * - POST   /patients/{id}/caregivers/invitations     Member 2, NOT built yet (A3, PROVISIONAL)
 *
 * Caregiver side (`CaregiverPortalApi`): no endpoint lists the patients who shared access with a
 * caregiver (D2), so the live adapter reports `canListPatients = false` instead of guessing.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { patientPath } from "@/features/patient-dashboard";
import type {
  AccessEventDTO,
  AccessGrantDTO,
  CaregiverInvitationCreate,
  CaregiverInvitationDTO,
  CaregiverPatientLinkDTO,
} from "@/features/caregiver-access/types";

export interface SharingApi {
  readonly isMock: boolean;
  listGrants(patientId: string): Promise<AccessGrantDTO[]>;
  revokeGrant(patientId: string, grantId: string): Promise<AccessGrantDTO>;
  inviteCaregiver(patientId: string, body: CaregiverInvitationCreate): Promise<CaregiverInvitationDTO>;
  listAccessHistory(patientId: string, limit?: number): Promise<AccessEventDTO[]>;
}

export interface CaregiverPortalApi {
  readonly isMock: boolean;
  /** False until D2 is resolved: there is no way to list a caregiver's patients yet. */
  readonly canListPatients: boolean;
  listMyPatients(): Promise<CaregiverPatientLinkDTO[]>;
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
      return apiRequest<CaregiverInvitationDTO>(
        patientPath(patientId, "caregivers/invitations"),
        { method: "POST", body: JSON.stringify(body) },
        ctx,
      );
    },
    async listAccessHistory(patientId, limit = 20) {
      const body = await apiRequest<PaginatedResponse<AccessEventDTO>>(
        `${patientPath(patientId, "access-history")}?limit=${limit}`,
        { method: "GET" },
        ctx,
      );
      return body.items;
    },
  };
}

export function createLiveCaregiverPortalApi(): CaregiverPortalApi {
  return {
    isMock: false,
    canListPatients: false,
    async listMyPatients() {
      return [];
    },
  };
}
