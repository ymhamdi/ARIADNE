/**
 * MOCK_ADAPTER — synthetic doctor workspace data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Every value is fabricated (AGENTS.md rule 5).
 * Patient B shows a scope-limited brief so the "withheld" UI can be demoed.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import { buildSyntheticTasks } from "@/features/care-coordination";
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import type {
  DoctorPatientBriefDTO,
  DoctorRosterDTO,
  PrescriptionCreatedDTO,
} from "@/features/doctor-workspace/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_DOCTOR_IDS = {
  patientA: "00000000-0000-4000-8000-0000000000a1",
  patientB: "00000000-0000-4000-8000-0000000000b2",
  clinicId: "00000000-0000-4000-8000-0000000000c1",
  diabetesCaseId: "00000000-0000-4000-8000-0000000d1a6e",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;
const MOCK_SECTIONS: DoctorPatientBriefDTO["mock_sections"] = [
  "active_medications",
  "allergies",
  "condition_cases",
  "profile",
  "recent_timeline",
];

export function buildSyntheticBriefs(now: Date = new Date()): Record<string, DoctorPatientBriefDTO> {
  const iso = (days: number) => new Date(now.getTime() + days * DAY_MS).toISOString();
  const tasks = buildSyntheticTasks(now);
  const { patientA, patientB, diabetesCaseId } = SYNTHETIC_DOCTOR_IDS;

  return {
    [patientA]: {
      patient_id: patientA,
      allowed_categories: [
        "profile",
        "allergies",
        "medications",
        "encounters",
        "care_tasks",
        "appointments",
        "diabetes",
      ],
      profile: {
        patient_id: patientA,
        display_name: "Salma Synthetic",
        date_of_birth: "1968-04-02",
        sex: "female",
        city: "Beja",
      },
      allergies: [
        {
          substance: "Penicillin (synthetic)",
          reaction: "Rash",
          severity: "severe",
          verification_status: "clinician_verified",
        },
      ],
      active_medications: [
        {
          medication_id: "00000000-0000-4000-8000-00000000ed01",
          name: "Metformin (synthetic)",
          dose_text: "850 mg twice daily",
          verification_status: "patient_confirmed",
        },
        {
          medication_id: "00000000-0000-4000-8000-00000000ed02",
          name: "Amlodipine (synthetic)",
          dose_text: "5 mg once daily",
          verification_status: "ai_extracted",
        },
      ],
      recent_timeline: [
        {
          occurred_at: iso(-1),
          category: "diabetes",
          title: "Glucose reading logged at home (demo)",
          verification_status: "self_reported",
        },
        {
          occurred_at: iso(-12),
          category: "encounters",
          title: "Discharge from regional hospital (demo)",
          verification_status: "clinician_verified",
        },
      ],
      active_condition_cases: [
        {
          id: diabetesCaseId,
          patient_id: patientA,
          module_type: "diabetes",
          status: "active",
          lead_clinician_id: null,
        },
      ],
      open_care_tasks: tasks.filter((t) => t.status === "pending" || t.status === "in_progress"),
      tasks_needing_confirmation: tasks.filter((t) => t.status === "status_unknown"),
      upcoming_appointments: [],
      withheld_sections: [],
      mock_sections: MOCK_SECTIONS,
      generated_at: now.toISOString(),
    },
    [patientB]: {
      patient_id: patientB,
      allowed_categories: ["profile", "medications"],
      profile: {
        patient_id: patientB,
        display_name: "Hedi Synthetic",
        date_of_birth: "1955-09-17",
        sex: "male",
        city: "Gafsa",
      },
      allergies: null,
      active_medications: [],
      recent_timeline: [],
      active_condition_cases: [],
      open_care_tasks: null,
      tasks_needing_confirmation: null,
      upcoming_appointments: null,
      withheld_sections: ["allergies", "care_tasks", "upcoming_appointments"],
      mock_sections: MOCK_SECTIONS,
      generated_at: now.toISOString(),
    },
  };
}

export interface MockDoctorOptions {
  now?: () => Date;
  verificationCode?: string;
}

export function createMockDoctorWorkspaceApi(options: MockDoctorOptions = {}): DoctorWorkspaceApi {
  const now = options.now ?? (() => new Date());
  const briefs = buildSyntheticBriefs(now());
  let seq = 0;
  const nextId = () => {
    seq += 1;
    return `00000000-0000-4000-a000-${seq.toString(16).padStart(12, "0")}`;
  };

  const roster: DoctorRosterDTO = {
    organization_id: SYNTHETIC_DOCTOR_IDS.clinicId,
    items: [
      {
        patient_id: SYNTHETIC_DOCTOR_IDS.patientA,
        display_name: "Salma Synthetic",
        date_of_birth: "1968-04-02",
        relationship_role: "general_practitioner",
        linked_since: new Date(now().getTime() - 90 * DAY_MS).toISOString(),
        open_task_count: 1,
        tasks_needing_confirmation: 1,
        next_appointment_at: new Date(now().getTime() + 6 * DAY_MS).toISOString(),
      },
      {
        patient_id: SYNTHETIC_DOCTOR_IDS.patientB,
        display_name: "Hedi Synthetic",
        date_of_birth: "1955-09-17",
        relationship_role: "shared_by_patient",
        linked_since: new Date(now().getTime() - 3 * DAY_MS).toISOString(),
        open_task_count: null,
        tasks_needing_confirmation: null,
        next_appointment_at: null,
      },
    ],
    mock_sections: ["care_team_directory", "profile"],
    generated_at: now().toISOString(),
  };

  return {
    isMock: true,
    async getRoster() {
      return roster;
    },
    async getBrief(patientId) {
      const brief = briefs[patientId];
      if (!brief) {
        throw new WaselCareApiError(
          403,
          "ACCESS_DENIED_RELATIONSHIP",
          "Clinician does not have an active care relationship or share grant.",
        );
      }
      return brief;
    },
    async createEncounter(patientId, body) {
      return {
        id: nextId(),
        patient_id: patientId,
        organization_id: SYNTHETIC_DOCTOR_IDS.clinicId,
        clinician_user_id: "00000000-0000-4000-8000-0000000000d1",
        encounter_type: body.encounter_type,
        start_at: body.start_at ?? now().toISOString(),
        end_at: body.end_at ?? null,
        status: body.status ?? "in_progress",
        reason: body.reason ?? null,
      };
    },
    async createNote(encounterId, body) {
      return {
        id: nextId(),
        encounter_id: encounterId,
        patient_id: SYNTHETIC_DOCTOR_IDS.patientA,
        author_user_id: "00000000-0000-4000-8000-0000000000d1",
        author_role: "clinician",
        organization_id: SYNTHETIC_DOCTOR_IDS.clinicId,
        note_type: body.note_type,
        body: body.body,
        signature_status: body.signature_status,
        signed_at: body.signature_status === "signed" ? now().toISOString() : null,
        parent_note_id: null,
        ai_generation_id: null,
      };
    },
    async issuePrescription(patientId, body): Promise<PrescriptionCreatedDTO> {
      const prescriptionId = nextId();
      const issuedAt = now().toISOString();
      return {
        prescription: {
          id: prescriptionId,
          patient_id: patientId,
          prescriber_user_id: nextId(),
          prescriber_name: body.prescriber_name ?? "Dr Amel Synthetic",
          organization_id: null,
          organization_name: body.organization_name ?? "Synthetic Clinic Beja",
          encounter_id: body.encounter_id ?? null,
          issued_at: issuedAt,
          valid_until: body.valid_until,
          status: "signed",
          signature_ref: "sig:synthetic",
          lines: body.lines.map((line) => ({
            id: nextId(),
            prescription_id: prescriptionId,
            drug_name: line.drug_name,
            drug_code: null,
            dose_text: line.dose_text,
            route: line.route,
            frequency: line.frequency,
            prescribed_quantity: line.prescribed_quantity,
            dispensed_quantity_total: 0,
            remaining_quantity: line.prescribed_quantity,
            duration_text: line.duration_text ?? null,
            instructions: line.instructions ?? null,
          })),
          created_at: issuedAt,
          updated_at: issuedAt,
        },
        verification_code: options.verificationCode ?? "SYNTHETIC-demo-code_not-a-real-prescription",
      };
    },
    async registerPatient(body) {
      const pid = nextId();
      return {
        patient: { id: pid, profile_status: "provisional" },
        profile: {
          patient_id: pid,
          first_name: body.first_name,
          last_name: body.last_name,
          date_of_birth: body.date_of_birth ?? null,
          preferred_language: body.preferred_language ?? "en",
          blood_type: body.blood_type ?? null,
        },
        claim_code: "DEMO-CLAIM-2026",
      };
    },
  };
}
