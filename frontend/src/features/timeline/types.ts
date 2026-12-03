/**
 * Timeline DTOs — mirror Member 2's `TimelineEventDTO` in
 * `backend/app/modules/patient_core/schemas.py` (branch `PatientCoreBackend`).
 *
 * `GET /api/v1/patients/{patient_id}/timeline` returns `PaginatedResponse<TimelineEventDTO>`,
 * ordered by `event_time` descending (then `created_at` descending) on the server.
 */
import type { DataCategory, VerificationStatus } from "@/lib/types/contracts";

export interface TimelineEventDTO {
  id: string;
  patient_id: string;
  event_time: string;
  /** Free string on the server; the projection currently emits `KNOWN_TIMELINE_EVENT_TYPES`. */
  event_type: string;
  title: string;
  summary_snippet: string | null;
  source_module: string;
  source_type: string;
  source_id: string;
  condition_case_id: string | null;
  data_category: DataCategory;
  verification_status: VerificationStatus;
  created_at: string;
}

/** Event types written by Patient Core's timeline subscribers (`patient_core/events.py`). */
export const KNOWN_TIMELINE_EVENT_TYPES = [
  "DocumentUploaded",
  "FactConfirmed",
  "EncounterSigned",
  "PrescriptionIssued",
  "MedicationDispensed",
  "CareTaskCreated",
  "ConditionCaseActivated",
  "ConditionMeasurementRecorded",
  "AIOutputReviewed",
] as const;

export type KnownTimelineEventType = (typeof KNOWN_TIMELINE_EVENT_TYPES)[number];

/** Query parameters accepted by the timeline endpoint (`before` is not used by this UI). */
export interface TimelineQuery {
  category?: DataCategory;
  conditionCaseId?: string;
  limit?: number;
  offset?: number;
}

export type TimelineFilter = "all" | "core" | "cancer" | "diabetes";
