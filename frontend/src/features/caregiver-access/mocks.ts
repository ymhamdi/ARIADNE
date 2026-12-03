/**
 * MOCK_ADAPTER — synthetic caregiver grants, invitations and access history (Member 3).
 * Every record is invented. Contacts use the reserved `example.org` domain.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import type { CaregiverPortalApi, SharingApi } from "@/features/caregiver-access/api";
import { CAREGIVER_ACTIONS } from "@/features/caregiver-access/permissions";
import type {
  AccessEventDTO,
  AccessGrantDTO,
  CaregiverInvitationDTO,
  CaregiverPatientLinkDTO,
} from "@/features/caregiver-access/types";

const DAY_MS = 24 * 60 * 60 * 1000;

export const SYNTHETIC_CAREGIVER_IDS = {
  activeGrant: "00000000-0000-4000-8000-00000000c9a1",
  revokedGrant: "00000000-0000-4000-8000-00000000c9a2",
  expiredGrant: "00000000-0000-4000-8000-00000000c9a3",
  caregiverUser: "00000000-0000-4000-8000-00000000cc01",
  formerCaregiverUser: "00000000-0000-4000-8000-00000000cc02",
} as const;

/** Accepted by the mock caregiver portal. Not a real code. */
export const SYNTHETIC_INVITATION_CODE = "synthetic-invitation-code";

function iso(now: Date, days: number): string {
  return new Date(now.getTime() + days * DAY_MS).toISOString();
}

export function buildSyntheticGrants(now: Date = new Date()): AccessGrantDTO[] {
  const base = {
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    grantee_org_id: null,
    grant_type: "caregiver_delegation" as const,
    purpose: "caregiver_support" as const,
    created_by_user_id: SYNTHETIC_PATIENT_IDS.userId,
  };
  return [
    {
      ...base,
      id: SYNTHETIC_CAREGIVER_IDS.activeGrant,
      grantee_user_id: SYNTHETIC_CAREGIVER_IDS.caregiverUser,
      permitted_actions: [
        CAREGIVER_ACTIONS.viewAppointments,
        CAREGIVER_ACTIONS.viewCareTasks,
        CAREGIVER_ACTIONS.manageCareTasks,
      ],
      data_categories: ["appointments", "care_tasks"],
      valid_from: iso(now, -12),
      valid_until: iso(now, 48),
      status: "active",
      created_at: iso(now, -12),
      revoked_at: null,
    },
    {
      ...base,
      id: SYNTHETIC_CAREGIVER_IDS.revokedGrant,
      grantee_user_id: SYNTHETIC_CAREGIVER_IDS.formerCaregiverUser,
      permitted_actions: [CAREGIVER_ACTIONS.viewAppointments],
      data_categories: ["appointments"],
      valid_from: iso(now, -60),
      valid_until: iso(now, 30),
      status: "revoked",
      created_at: iso(now, -60),
      revoked_at: iso(now, -20),
    },
    {
      ...base,
      id: SYNTHETIC_CAREGIVER_IDS.expiredGrant,
      grantee_user_id: SYNTHETIC_CAREGIVER_IDS.formerCaregiverUser,
      permitted_actions: [CAREGIVER_ACTIONS.viewCareTasks],
      data_categories: ["care_tasks"],
      valid_from: iso(now, -120),
      valid_until: iso(now, -90),
      status: "expired",
      created_at: iso(now, -120),
      revoked_at: null,
    },
  ];
}

export function buildSyntheticAccessHistory(now: Date = new Date()): AccessEventDTO[] {
  const event = (n: number, daysAgo: number, fields: Partial<AccessEventDTO>): AccessEventDTO => ({
    id: `00000000-0000-4000-8000-00000000ae${n.toString(16).padStart(2, "0")}`,
    actor_user_id: SYNTHETIC_CAREGIVER_IDS.caregiverUser,
    actor_role: "caregiver",
    organization_id: null,
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    action: "view_appointments",
    resource_type: "appointment",
    resource_id: null,
    purpose: "caregiver_support",
    outcome: "allowed",
    request_id: `req_syn_${n}`,
    metadata_json: null,
    created_at: iso(now, -daysAgo),
    ...fields,
  });
  return [
    event(1, 0.2, {}),
    event(2, 1, { action: "care_task.status_changed", resource_type: "care_task" }),
    event(3, 3, { actor_user_id: SYNTHETIC_PATIENT_IDS.doctorId, actor_role: "clinician", action: "patient.summary.read", resource_type: "patient_summary", purpose: "treatment" }),
    event(4, 20, { actor_user_id: SYNTHETIC_CAREGIVER_IDS.formerCaregiverUser, outcome: "denied" }),
  ];
}

export interface MockSharingOptions {
  grants?: AccessGrantDTO[];
  history?: AccessEventDTO[];
  now?: () => Date;
}

export function createMockSharingApi(options: MockSharingOptions = {}): SharingApi {
  const now = options.now ?? (() => new Date());
  const grants = (options.grants ?? buildSyntheticGrants(now())).map((g) => ({ ...g }));
  const history = options.history ?? buildSyntheticAccessHistory(now());
  const invitations: CaregiverInvitationDTO[] = [];
  let counter = 0;

  function assertPatient(patientId: string) {
    if (patientId !== SYNTHETIC_PATIENT_IDS.patientId) {
      throw new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "MOCK_ADAPTER: no relationship with this patient.");
    }
  }

  return {
    isMock: true,
    async listGrants(patientId) {
      assertPatient(patientId);
      return grants.map((g) => ({ ...g }));
    },
    async revokeGrant(patientId, grantId) {
      assertPatient(patientId);
      const grant = grants.find((g) => g.id === grantId);
      if (!grant) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: grant not found.");
      if (grant.status === "active") {
        grant.status = "revoked";
        grant.revoked_at = now().toISOString();
      }
      return { ...grant };
    },
    async inviteCaregiver(patientId, body) {
      assertPatient(patientId);
      if (!body.invited_contact.trim() || body.requested_actions.length === 0) {
        throw new WaselCareApiError(422, "VALIDATION_ERROR", "Give a contact and at least one permission.");
      }
      if (new Date(body.valid_until) <= now()) {
        throw new WaselCareApiError(422, "VALIDATION_ERROR", "The end date must be in the future.");
      }
      counter += 1;
      const invitation: CaregiverInvitationDTO = {
        id: `00000000-0000-4000-8000-00000000b1${counter.toString(16).padStart(2, "0")}`,
        patient_id: patientId,
        invited_contact: body.invited_contact.trim(),
        requested_actions: [...body.requested_actions],
        requested_categories: [...body.requested_categories],
        valid_until: body.valid_until,
        expires_at: iso(now(), 7),
        status: "pending",
        created_at: now().toISOString(),
      };
      invitations.unshift(invitation);
      return { invitation: { ...invitation }, invitation_token: `${SYNTHETIC_INVITATION_CODE}-${counter}` };
    },
    async listPendingInvitations(patientId) {
      assertPatient(patientId);
      return invitations.filter((i) => i.status === "pending").map((i) => ({ ...i }));
    },
    async cancelInvitation(patientId, invitationId) {
      assertPatient(patientId);
      const invitation = invitations.find((i) => i.id === invitationId);
      if (!invitation) throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: invitation not found.");
      invitation.status = "revoked";
      return { ...invitation };
    },
    async listAccessHistory(patientId, limit = 20) {
      assertPatient(patientId);
      return history
        .filter((e) => e.actor_user_id !== SYNTHETIC_PATIENT_IDS.userId)
        .slice(0, limit)
        .map((e) => ({ ...e }));
    },
  };
}

export function buildSyntheticCaregiverLinks(now: Date = new Date()): CaregiverPatientLinkDTO[] {
  return [
    {
      grant_id: SYNTHETIC_CAREGIVER_IDS.activeGrant,
      patient_id: SYNTHETIC_PATIENT_IDS.patientId,
      patient_display_name: "Salma Testpatient (synthetic)",
      permitted_actions: [
        CAREGIVER_ACTIONS.viewAppointments,
        CAREGIVER_ACTIONS.viewCareTasks,
        CAREGIVER_ACTIONS.manageCareTasks,
      ],
      data_categories: ["appointments", "care_tasks"],
      valid_until: iso(now, 48),
    },
  ];
}

export function createMockCaregiverPortalApi(
  options: {
    links?: CaregiverPatientLinkDTO[];
    /** What accepting a synthetic code adds to the list. */
    invited?: CaregiverPatientLinkDTO;
    now?: () => Date;
  } = {},
): CaregiverPortalApi {
  const now = options.now ?? (() => new Date());
  const links = [...(options.links ?? buildSyntheticCaregiverLinks(now()))];
  return {
    isMock: true,
    async listMyPatients() {
      return links.map((l) => ({ ...l }));
    },
    async acceptInvitation(code) {
      if (!code.startsWith(SYNTHETIC_INVITATION_CODE)) {
        throw new WaselCareApiError(404, "RESOURCE_NOT_FOUND", "MOCK_ADAPTER: unknown invitation code.");
      }
      const added = options.invited ?? buildSyntheticCaregiverLinks(now())[0];
      if (!links.some((l) => l.grant_id === added.grant_id)) links.push(added);
    },
  };
}
