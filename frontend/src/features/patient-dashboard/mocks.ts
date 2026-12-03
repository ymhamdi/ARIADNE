/**
 * MOCK_ADAPTER — synthetic Patient Core data for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). Every value is fictional and must never be replaced
 * with real patient data (AGENTS.md rule 5). The patient UUID matches the synthetic patient used by
 * Members 4 and 5 so mocked features line up with each other.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ProvenanceMetadata, VerificationStatus } from "@/lib/types/contracts";
import type { PatientCoreApi } from "@/features/patient-dashboard/api";
import type { PatientSummaryDTO } from "@/features/patient-dashboard/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_PATIENT_IDS = {
  patientId: "00000000-0000-4000-8000-0000000000a1",
  userId: "00000000-0000-4000-8000-0000000000b1",
  doctorId: "00000000-0000-4000-8000-0000000000d1",
  clinicId: "00000000-0000-4000-8000-0000000000c1",
  documentId: "00000000-0000-4000-8000-00000000d0c1",
  diabetesCaseId: "00000000-0000-4000-8000-0000000d1ab1",
} as const;

const DAY_MS = 24 * 60 * 60 * 1000;

function provenance(
  status: VerificationStatus,
  category: ProvenanceMetadata["data_category"],
  at: string,
  overrides: Partial<ProvenanceMetadata> = {},
): ProvenanceMetadata {
  const byClinician = status === "clinician_verified";
  return {
    recorded_by_user_id: byClinician ? SYNTHETIC_PATIENT_IDS.doctorId : SYNTHETIC_PATIENT_IDS.userId,
    recorded_by_role: byClinician ? "clinician" : "patient",
    organization_id: byClinician ? SYNTHETIC_PATIENT_IDS.clinicId : null,
    source_type: byClinician ? "clinician_entry" : "patient_input",
    source_id: null,
    source_reference: null,
    verification_status: status,
    data_category: category,
    created_at: at,
    updated_at: at,
    effective_at: at,
    ...overrides,
  };
}

function fromDocument(category: ProvenanceMetadata["data_category"], at: string, page: number, span: string) {
  return provenance("ai_extracted", category, at, {
    source_type: "document_extraction",
    source_id: SYNTHETIC_PATIENT_IDS.documentId,
    source_reference: {
      document_id: SYNTHETIC_PATIENT_IDS.documentId,
      page_number: page,
      section: "Discharge summary",
      text_span: span,
    },
  });
}

export function buildSyntheticSummary(now: Date = new Date()): PatientSummaryDTO {
  const ago = (days: number) => new Date(now.getTime() - days * DAY_MS).toISOString();
  const pid = SYNTHETIC_PATIENT_IDS.patientId;

  return {
    patient: {
      id: pid,
      user_id: SYNTHETIC_PATIENT_IDS.userId,
      profile_status: "active",
      created_by_org_id: null,
      created_at: ago(400),
      updated_at: ago(10),
    },
    profile: {
      patient_id: pid,
      first_name: "Salma",
      last_name: "Testpatient (synthetic)",
      date_of_birth: "1968-03-14",
      sex_at_birth: "female",
      blood_type: "A+",
      preferred_language: "fr",
      emergency_contact_name: "Karim Testpatient (synthetic)",
      emergency_contact_phone: "+216 00 000 000",
      created_at: ago(400),
      updated_at: ago(10),
    },
    identifiers: [
      {
        id: "00000000-0000-4000-8000-00000000e101",
        patient_id: pid,
        system: "clinic_dossier",
        value: "DEMO-0001",
        issuer_org_id: SYNTHETIC_PATIENT_IDS.clinicId,
        created_at: ago(400),
      },
    ],
    allergies: [
      {
        id: "00000000-0000-4000-8000-00000000a101",
        patient_id: pid,
        substance: "Penicillin",
        reaction: "Hives",
        severity: "severe",
        provenance: provenance("clinician_verified", "allergies", ago(300)),
      },
      {
        id: "00000000-0000-4000-8000-00000000a102",
        patient_id: pid,
        substance: "Sulfonamides",
        reaction: "Rash",
        severity: "moderate",
        provenance: fromDocument("allergies", ago(3), 2, "Allergy: sulfonamides (rash)"),
      },
    ],
    conditions: [
      {
        id: "00000000-0000-4000-8000-00000000c101",
        patient_id: pid,
        label: "Type 2 diabetes",
        icd_or_code: "E11",
        clinical_status: "active",
        onset_date: "2015-06-01",
        linked_condition_case_id: SYNTHETIC_PATIENT_IDS.diabetesCaseId,
        provenance: provenance("clinician_verified", "general_conditions", ago(200)),
      },
      {
        id: "00000000-0000-4000-8000-00000000c102",
        patient_id: pid,
        label: "High blood pressure",
        icd_or_code: null,
        clinical_status: "active",
        onset_date: null,
        linked_condition_case_id: null,
        provenance: provenance("self_reported", "general_conditions", ago(120)),
      },
      {
        id: "00000000-0000-4000-8000-00000000c103",
        patient_id: pid,
        label: "Iron-deficiency anaemia",
        icd_or_code: null,
        clinical_status: "active",
        onset_date: null,
        linked_condition_case_id: null,
        provenance: fromDocument("general_conditions", ago(3), 1, "Iron-deficiency anaemia noted"),
      },
    ],
    recent_observations: [
      {
        id: "00000000-0000-4000-8000-00000000b101",
        patient_id: pid,
        code: "hba1c",
        label: "HbA1c",
        value_numeric: 7.2,
        value_text: null,
        unit: "%",
        effective_at: ago(30),
        condition_case_id: SYNTHETIC_PATIENT_IDS.diabetesCaseId,
        provenance: provenance("clinician_verified", "observations", ago(30)),
      },
      {
        id: "00000000-0000-4000-8000-00000000b102",
        patient_id: pid,
        code: "bp",
        label: "Blood pressure",
        value_numeric: null,
        value_text: "135/85",
        unit: "mmHg",
        effective_at: ago(2),
        condition_case_id: null,
        provenance: provenance("self_reported", "observations", ago(2)),
      },
    ],
    recent_encounters: [],
    allowed_categories: [
      "profile",
      "allergies",
      "general_conditions",
      "observations",
      "documents",
      "medications",
      "prescriptions",
      "encounters",
      "care_tasks",
      "appointments",
      "cancer",
      "diabetes",
    ],
  };
}

export interface MockPatientCoreOptions {
  summary?: PatientSummaryDTO;
  now?: () => Date;
}

export function createMockPatientCoreApi(options: MockPatientCoreOptions = {}): PatientCoreApi {
  const now = options.now ?? (() => new Date());
  return {
    isMock: true,
    async getSummary(patientId) {
      const summary = options.summary ?? buildSyntheticSummary(now());
      if (patientId !== summary.patient.id) {
        // Mirrors the server: a patient can only read their own record.
        throw new WaselCareApiError(
          403,
          "ACCESS_DENIED_RELATIONSHIP",
          "MOCK_ADAPTER: no relationship with this patient.",
        );
      }
      // Hand out a copy so components can never mutate the fixture.
      return JSON.parse(JSON.stringify(summary)) as PatientSummaryDTO;
    },
  };
}
