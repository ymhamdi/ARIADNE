/**
 * MOCK_ADAPTER — synthetic medicines and prescriptions (Member 3).
 *
 * Every record is invented. Medicines line up with the synthetic patient used by the dashboard
 * (type 2 diabetes, high blood pressure, anaemia, a cancer follow-up). Verification codes are
 * obviously fake ("SYN-…").
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ProvenanceMetadata, ProvenanceSourceType, VerificationStatus } from "@/lib/types/contracts";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import { cleanMedicationInput, type MedicationsApi } from "@/features/patient-medications/api";
import type {
  MedicationStatementCreate,
  MedicationStatementDTO,
  PrescriptionDTO,
  PrescriptionLineDTO,
} from "@/features/patient-medications/types";

const DAY_MS = 24 * 60 * 60 * 1000;

export const SYNTHETIC_MEDICATION_CASE_IDS = {
  cancer: "00000000-0000-4000-8000-0000000ca5e1",
  diabetes: SYNTHETIC_PATIENT_IDS.diabetesCaseId,
} as const;

export const SYNTHETIC_PRESCRIPTION_IDS = {
  diabetes: "00000000-0000-4000-8000-0000000e0c01",
  oncology: "00000000-0000-4000-8000-0000000e0c02",
  bloodPressure: "00000000-0000-4000-8000-0000000e0c03",
  expired: "00000000-0000-4000-8000-0000000e0c04",
} as const;

function iso(now: Date, days: number): string {
  return new Date(now.getTime() + days * DAY_MS).toISOString();
}

function provenance(
  now: Date,
  daysAgo: number,
  status: VerificationStatus,
  sourceType: ProvenanceSourceType,
  extra: Partial<ProvenanceMetadata> = {},
): ProvenanceMetadata {
  const at = iso(now, -daysAgo);
  const byPatient = sourceType === "patient_input" || sourceType === "document_extraction";
  return {
    recorded_by_user_id: byPatient ? SYNTHETIC_PATIENT_IDS.userId : SYNTHETIC_PATIENT_IDS.doctorId,
    recorded_by_role: byPatient ? "patient" : "clinician",
    organization_id: byPatient ? null : SYNTHETIC_PATIENT_IDS.clinicId,
    source_type: sourceType,
    source_id: null,
    source_reference: null,
    verification_status: status,
    data_category: "medications",
    created_at: at,
    updated_at: at,
    effective_at: at,
    ...extra,
  };
}

function line(id: string, prescriptionId: string, fields: Partial<PrescriptionLineDTO>): PrescriptionLineDTO {
  return {
    id,
    prescription_id: prescriptionId,
    drug_name: "",
    dose_text: null,
    route: "oral",
    frequency: null,
    prescribed_quantity: 0,
    dispensed_quantity_total: 0,
    duration_text: null,
    instructions: null,
    ...fields,
  };
}

export function buildSyntheticPrescriptions(now: Date = new Date()): PrescriptionDTO[] {
  const P = SYNTHETIC_PRESCRIPTION_IDS;
  const base = {
    patient_id: SYNTHETIC_PATIENT_IDS.patientId,
    prescriber_user_id: SYNTHETIC_PATIENT_IDS.doctorId,
    organization_id: SYNTHETIC_PATIENT_IDS.clinicId,
    encounter_id: null,
  };
  return [
    {
      ...base,
      id: P.diabetes,
      issued_at: iso(now, -2),
      valid_until: iso(now, 28),
      status: "signed",
      verification_code: "SYN-4821",
      lines: [
        line("00000000-0000-4000-8000-0000000e1101", P.diabetes, {
          drug_name: "Metformin",
          dose_text: "850 mg",
          frequency: "Twice a day with meals",
          prescribed_quantity: 60,
          dispensed_quantity_total: 0,
          duration_text: "30 days",
        }),
      ],
    },
    {
      ...base,
      id: P.oncology,
      issued_at: iso(now, -9),
      valid_until: iso(now, 21),
      status: "partially_dispensed",
      verification_code: "SYN-7350",
      lines: [
        line("00000000-0000-4000-8000-0000000e1201", P.oncology, {
          drug_name: "Ondansetron",
          dose_text: "8 mg",
          frequency: "Up to twice a day if needed",
          prescribed_quantity: 30,
          dispensed_quantity_total: 10,
          duration_text: "During treatment cycles",
          instructions: "Synthetic instruction: take before the treatment session.",
        }),
        line("00000000-0000-4000-8000-0000000e1202", P.oncology, {
          drug_name: "Mouthwash (synthetic)",
          dose_text: "10 ml",
          route: "mouth rinse",
          frequency: "Three times a day",
          prescribed_quantity: 2,
          dispensed_quantity_total: 2,
        }),
      ],
    },
    {
      ...base,
      id: P.bloodPressure,
      issued_at: iso(now, -40),
      valid_until: iso(now, -10),
      status: "dispensed",
      lines: [
        line("00000000-0000-4000-8000-0000000e1301", P.bloodPressure, {
          drug_name: "Amlodipine",
          dose_text: "5 mg",
          frequency: "Once a day",
          prescribed_quantity: 30,
          dispensed_quantity_total: 30,
        }),
      ],
    },
    {
      ...base,
      id: P.expired,
      issued_at: iso(now, -95),
      valid_until: iso(now, -65),
      status: "expired",
      lines: [
        line("00000000-0000-4000-8000-0000000e1401", P.expired, {
          drug_name: "Omeprazole",
          dose_text: "20 mg",
          frequency: "Once a day",
          prescribed_quantity: 28,
          dispensed_quantity_total: 0,
        }),
      ],
    },
  ];
}

export function buildSyntheticMedications(now: Date = new Date()): MedicationStatementDTO[] {
  const base = { patient_id: SYNTHETIC_PATIENT_IDS.patientId, drug_code: null, route: "oral" };
  return [
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d01",
      drug_name: "Metformin",
      dose_text: "850 mg",
      frequency: "Twice a day with meals",
      status: "active",
      prescription_line_id: "00000000-0000-4000-8000-0000000e1101",
      condition_case_ids: [SYNTHETIC_MEDICATION_CASE_IDS.diabetes],
      provenance: provenance(now, 2, "clinician_verified", "clinician_entry"),
    },
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d02",
      drug_name: "Ondansetron",
      dose_text: "8 mg",
      frequency: "Up to twice a day if needed",
      status: "active",
      prescription_line_id: "00000000-0000-4000-8000-0000000e1201",
      condition_case_ids: [SYNTHETIC_MEDICATION_CASE_IDS.cancer],
      provenance: provenance(now, 9, "clinician_verified", "clinician_entry"),
    },
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d03",
      drug_name: "Amlodipine",
      dose_text: "5 mg",
      frequency: "Once a day",
      status: "active",
      prescription_line_id: "00000000-0000-4000-8000-0000000e1301",
      provenance: provenance(now, 40, "clinician_verified", "clinician_entry"),
    },
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d04",
      drug_name: "Ferrous sulfate",
      dose_text: "200 mg",
      frequency: "Once a day",
      status: "active",
      prescription_line_id: null,
      provenance: provenance(now, 5, "patient_confirmed", "document_extraction", {
        source_id: SYNTHETIC_PATIENT_IDS.documentId,
      }),
    },
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d05",
      drug_name: "Paracetamol",
      dose_text: "500 mg",
      frequency: "When needed for pain",
      status: "active",
      prescription_line_id: null,
      provenance: provenance(now, 14, "self_reported", "patient_input"),
    },
    {
      ...base,
      id: "00000000-0000-4000-8000-0000000e3d06",
      drug_name: "Omeprazole",
      dose_text: "20 mg",
      frequency: "Once a day",
      status: "stopped",
      prescription_line_id: null,
      provenance: provenance(now, 70, "clinician_verified", "clinician_entry"),
    },
  ];
}

export interface MockMedicationsOptions {
  medications?: MedicationStatementDTO[];
  prescriptions?: PrescriptionDTO[];
  now?: () => Date;
}

export function createMockMedicationsApi(options: MockMedicationsOptions = {}): MedicationsApi {
  const now = options.now ?? (() => new Date());
  const medications = (options.medications ?? buildSyntheticMedications(now())).map((m) => ({ ...m }));
  const prescriptions = options.prescriptions ?? buildSyntheticPrescriptions(now());
  let counter = 0;

  function assertPatient(patientId: string) {
    if (patientId !== SYNTHETIC_PATIENT_IDS.patientId) {
      throw new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "MOCK_ADAPTER: no relationship with this patient.");
    }
  }

  return {
    isMock: true,
    async listMedications(patientId) {
      assertPatient(patientId);
      return medications.map((m) => ({ ...m }));
    },
    async addMedication(patientId, input: MedicationStatementCreate) {
      assertPatient(patientId);
      const body = cleanMedicationInput(input);
      if (body.drug_name.length < 2) {
        throw new WaselCareApiError(422, "VALIDATION_ERROR", "Enter the name of the medicine.", {
          field: "drug_name",
        });
      }
      counter += 1;
      const created: MedicationStatementDTO = {
        id: `00000000-0000-4000-8000-0000000e9${counter.toString(16).padStart(3, "0")}`,
        patient_id: patientId,
        drug_name: body.drug_name,
        drug_code: null,
        dose_text: body.dose_text ?? null,
        route: body.route ?? null,
        frequency: body.frequency ?? null,
        status: "active",
        prescription_line_id: null,
        // The server, not the client, decides provenance: a patient entry is always self-reported.
        provenance: provenance(now(), 0, "self_reported", "patient_input"),
      };
      medications.unshift(created);
      return { ...created };
    },
    async listPrescriptions(patientId) {
      assertPatient(patientId);
      return prescriptions.map((p) => ({ ...p, lines: p.lines.map((l) => ({ ...l })) }));
    },
  };
}
