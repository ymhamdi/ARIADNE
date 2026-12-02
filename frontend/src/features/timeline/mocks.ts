/**
 * MOCK_ADAPTER — synthetic timeline events for local development and tests.
 *
 * NOT a real integration (AGENTS.md rule 13). All events are fictional. The adapter reproduces the
 * server's behaviour (`patient_core.service.get_timeline`): newest first, exact `data_category`
 * filter, optional `condition_case_id` filter, offset/limit slicing in a pagination envelope.
 * Like the real projection, it never emits `ai_extracted` events: only confirmed facts reach the
 * timeline.
 */
import { WaselCareApiError } from "@/lib/api-client/client";
import type { DataCategory, PaginatedResponse, VerificationStatus } from "@/lib/types/contracts";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import type { TimelineApi } from "@/features/timeline/api";
import type { TimelineEventDTO } from "@/features/timeline/types";

export const MOCK_ADAPTER = true;

export const SYNTHETIC_CASE_IDS = {
  cancer: "00000000-0000-4000-8000-0000000ca5e1",
  diabetes: SYNTHETIC_PATIENT_IDS.diabetesCaseId,
} as const;

const HOUR_MS = 60 * 60 * 1000;

interface Template {
  hoursAgo: number;
  event_type: string;
  title: string;
  summary_snippet?: string;
  source_module: string;
  source_type: string;
  data_category: DataCategory;
  verification_status: VerificationStatus;
  case?: keyof typeof SYNTHETIC_CASE_IDS;
}

const TEMPLATES: Template[] = [
  { hoursAgo: 2, event_type: "ConditionMeasurementRecorded", title: "Blood glucose reading recorded", summary_snippet: "Fasting reading entered by the patient.", source_module: "diabetes", source_type: "glucose_reading", data_category: "diabetes", verification_status: "self_reported", case: "diabetes" },
  { hoursAgo: 20, event_type: "CareTaskCreated", title: "Follow-up blood test requested", source_module: "coordination", source_type: "care_task", data_category: "care_tasks", verification_status: "clinician_verified" },
  { hoursAgo: 30, event_type: "FactConfirmed", title: "Extracted allergies fact confirmed", source_module: "documents", source_type: "extracted_fact", data_category: "allergies", verification_status: "patient_confirmed" },
  { hoursAgo: 31, event_type: "DocumentUploaded", title: "Document uploaded (discharge summary)", source_module: "documents", source_type: "document", data_category: "documents", verification_status: "self_reported" },
  { hoursAgo: 50, event_type: "ConditionMeasurementRecorded", title: "Side effect reported", summary_snippet: "Fatigue, grade 2, logged by the patient.", source_module: "cancer", source_type: "symptom_report", data_category: "cancer", verification_status: "self_reported", case: "cancer" },
  { hoursAgo: 72, event_type: "EncounterSigned", title: "Consultation note signed", summary_snippet: "Oncology follow-up consultation.", source_module: "patient_core", source_type: "clinical_note", data_category: "encounters", verification_status: "clinician_verified" },
  { hoursAgo: 75, event_type: "AIOutputReviewed", title: "AI consultation prep rejected", source_module: "ai", source_type: "ai_output", data_category: "encounters", verification_status: "rejected" },
  { hoursAgo: 96, event_type: "MedicationDispensed", title: "Medication dispensed", source_module: "medication", source_type: "dispense_event", data_category: "medications", verification_status: "clinician_verified" },
  { hoursAgo: 100, event_type: "PrescriptionIssued", title: "Prescription issued", source_module: "medication", source_type: "prescription", data_category: "prescriptions", verification_status: "clinician_verified" },
  { hoursAgo: 140, event_type: "ConditionMeasurementRecorded", title: "HbA1c result recorded", summary_snippet: "Entered by the diabetes care team.", source_module: "diabetes", source_type: "hba1c_result", data_category: "diabetes", verification_status: "clinician_verified", case: "diabetes" },
  { hoursAgo: 200, event_type: "ConditionMeasurementRecorded", title: "Chemotherapy session completed", source_module: "cancer", source_type: "treatment_session", data_category: "cancer", verification_status: "clinician_verified", case: "cancer" },
  { hoursAgo: 260, event_type: "DocumentUploaded", title: "Document uploaded (lab report)", source_module: "documents", source_type: "document", data_category: "documents", verification_status: "clinician_verified" },
  { hoursAgo: 300, event_type: "FactConfirmed", title: "Extracted observations fact confirmed", source_module: "documents", source_type: "extracted_fact", data_category: "observations", verification_status: "patient_confirmed" },
  { hoursAgo: 400, event_type: "ConditionMeasurementRecorded", title: "Blood glucose reading recorded", source_module: "diabetes", source_type: "glucose_reading", data_category: "diabetes", verification_status: "self_reported", case: "diabetes" },
  { hoursAgo: 520, event_type: "ConditionCaseActivated", title: "Cancer follow-up activated", source_module: "condition_registry", source_type: "condition_case", data_category: "cancer", verification_status: "clinician_verified", case: "cancer" },
  { hoursAgo: 700, event_type: "EncounterSigned", title: "Consultation note signed", summary_snippet: "General practice review.", source_module: "patient_core", source_type: "clinical_note", data_category: "encounters", verification_status: "clinician_verified" },
  { hoursAgo: 900, event_type: "CareTaskCreated", title: "Eye examination reminder", source_module: "coordination", source_type: "care_task", data_category: "care_tasks", verification_status: "clinician_verified", case: "diabetes" },
  { hoursAgo: 1200, event_type: "ConditionCaseActivated", title: "Diabetes follow-up activated", source_module: "condition_registry", source_type: "condition_case", data_category: "diabetes", verification_status: "clinician_verified", case: "diabetes" },
  { hoursAgo: 1500, event_type: "PrescriptionIssued", title: "Prescription issued", source_module: "medication", source_type: "prescription", data_category: "prescriptions", verification_status: "clinician_verified" },
  { hoursAgo: 1800, event_type: "DocumentUploaded", title: "Document uploaded (referral letter)", source_module: "documents", source_type: "document", data_category: "documents", verification_status: "self_reported" },
  { hoursAgo: 2100, event_type: "FactConfirmed", title: "Extracted general conditions fact confirmed", source_module: "documents", source_type: "extracted_fact", data_category: "general_conditions", verification_status: "patient_confirmed" },
  { hoursAgo: 2500, event_type: "EncounterSigned", title: "Consultation note signed", source_module: "patient_core", source_type: "clinical_note", data_category: "encounters", verification_status: "clinician_verified" },
];

export function buildSyntheticTimeline(now: Date = new Date()): TimelineEventDTO[] {
  return TEMPLATES.map((t, i) => {
    const at = new Date(now.getTime() - t.hoursAgo * HOUR_MS).toISOString();
    const n = (i + 1).toString(16).padStart(12, "0");
    return {
      id: `00000000-0000-4000-a000-${n}`,
      patient_id: SYNTHETIC_PATIENT_IDS.patientId,
      event_time: at,
      event_type: t.event_type,
      title: t.title,
      summary_snippet: t.summary_snippet ?? null,
      source_module: t.source_module,
      source_type: t.source_type,
      source_id: `00000000-0000-4000-b000-${n}`,
      condition_case_id: t.case ? SYNTHETIC_CASE_IDS[t.case] : null,
      data_category: t.data_category,
      verification_status: t.verification_status,
      created_at: at,
    };
  });
}

export interface MockTimelineOptions {
  events?: TimelineEventDTO[];
  patientId?: string;
  now?: () => Date;
}

export function createMockTimelineApi(options: MockTimelineOptions = {}): TimelineApi {
  const patientId = options.patientId ?? SYNTHETIC_PATIENT_IDS.patientId;
  const now = options.now ?? (() => new Date());

  return {
    isMock: true,
    async listEvents(requestedId, query = {}): Promise<PaginatedResponse<TimelineEventDTO>> {
      if (requestedId !== patientId) {
        throw new WaselCareApiError(
          403,
          "ACCESS_DENIED_RELATIONSHIP",
          "MOCK_ADAPTER: no relationship with this patient.",
        );
      }
      const limit = Math.min(Math.max(query.limit ?? 20, 1), 100);
      const offset = Math.max(query.offset ?? 0, 0);
      const rows = (options.events ?? buildSyntheticTimeline(now()))
        .filter((e) => (query.category ? e.data_category === query.category : true))
        .filter((e) => (query.conditionCaseId ? e.condition_case_id === query.conditionCaseId : true))
        .sort(
          (a, b) =>
            b.event_time.localeCompare(a.event_time) || b.created_at.localeCompare(a.created_at),
        );
      const items = rows.slice(offset, offset + limit).map((e) => ({ ...e }));
      return { items, total: rows.length, limit, offset, has_more: offset + items.length < rows.length };
    },
  };
}
