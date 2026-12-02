/**
 * Clinic workspace API adapter (Member 4).
 *
 * Clinic staff see demographics and scheduling only: this adapter has no method that reads notes,
 * documents, medications or condition records. Appointments go through the coordination API.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  CareTeamAssignmentCreate,
  CareTeamMembershipDTO,
  ClinicianOption,
  ProvisionalPatientCreate,
  ProvisionalPatientCreated,
} from "@/features/clinic-workspace/types";

export interface ClinicApi {
  readonly isMock: boolean;
  /** Member 2: `POST /patients` with `profile_status = "provisional"`. */
  registerProvisionalPatient(body: ProvisionalPatientCreate): Promise<ProvisionalPatientCreated>;
  /** Proposed Member 1 endpoint: `GET /organizations/{org_id}/memberships?role=clinician`. */
  listClinicians(organizationId: string): Promise<ClinicianOption[]>;
  /** Member 1: `POST /patients/{patient_id}/care-team`. */
  assignCareTeam(patientId: string, body: CareTeamAssignmentCreate): Promise<CareTeamMembershipDTO>;
}

export function createLiveClinicApi(ctx: ApiClientContext): ClinicApi {
  const post = <T,>(path: string, body: unknown) =>
    apiRequest<T>(path, { method: "POST", body: JSON.stringify(body) }, ctx);
  const id = encodeURIComponent;
  return {
    isMock: false,
    registerProvisionalPatient: (body) => post("/patients", body),
    listClinicians: async (organizationId) => {
      const rows = await apiRequest<Array<{ user_id: string; display_name?: string | null }>>(
        `/organizations/${id(organizationId)}/memberships?role=clinician`,
        {},
        ctx,
      );
      return rows.map((r) => ({ user_id: r.user_id, display_name: r.display_name ?? r.user_id }));
    },
    assignCareTeam: (patientId, body) => post(`/patients/${id(patientId)}/care-team`, body),
  };
}
