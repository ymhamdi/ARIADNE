/**
 * MOCK_ADAPTER — synthetic clinic data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13); all values are fabricated (rule 5).
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ClinicApi } from "@/features/clinic-workspace/api";
import type { CareTeamMembershipDTO, ClinicianOption } from "@/features/clinic-workspace/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_CLINIC = {
  organizationId: "00000000-0000-4000-8000-0000000000c1",
  clinicians: [
    { user_id: "00000000-0000-4000-8000-0000000000d1", display_name: "Dr Amel Synthetic (GP)" },
    { user_id: "00000000-0000-4000-8000-0000000000d2", display_name: "Dr Karim Synthetic (Endocrinology)" },
  ] satisfies ClinicianOption[],
} as const;

export interface MockClinicOptions {
  now?: () => Date;
  claimCode?: string;
}

export function createMockClinicApi(options: MockClinicOptions = {}): ClinicApi {
  const now = options.now ?? (() => new Date());
  let seq = 0;
  const nextId = () => `00000000-0000-4000-c000-${(++seq).toString(16).padStart(12, "0")}`;
  const assignments: CareTeamMembershipDTO[] = [];

  return {
    isMock: true,
    async registerProvisionalPatient() {
      return {
        patient_id: nextId(),
        profile_status: "provisional",
        claim_code: options.claimCode ?? "CLAIM-DEMO-4821",
      };
    },
    async listClinicians() {
      return [...SYNTHETIC_CLINIC.clinicians];
    },
    async assignCareTeam(patientId, body) {
      if (!SYNTHETIC_CLINIC.clinicians.some((c) => c.user_id === body.clinician_user_id)) {
        throw new WaselCareApiError(
          400,
          "VALIDATION_ERROR",
          "Target user must hold an active clinician membership in the organization.",
        );
      }
      if (assignments.some((a) => a.patient_id === patientId && a.clinician_user_id === body.clinician_user_id)) {
        throw new WaselCareApiError(409, "DUPLICATE_RESOURCE", "This clinician is already on the care team.");
      }
      const membership: CareTeamMembershipDTO = {
        id: nextId(),
        patient_id: patientId,
        status: "active",
        start_at: now().toISOString(),
        end_at: body.end_at ?? null,
        ...body,
      };
      assignments.push(membership);
      return membership;
    },
  };
}
