/**
 * Doctor workspace API adapter (Member 4).
 *
 * Reads come from the Member 4 BFF (`/workspaces/doctor/*`). Writes go straight to the owning
 * modules: encounters, notes and prescriptions to Member 2. The backend enforces every rule;
 * the UI only adds client-side validation and explicit signing confirmations.
 */
import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  ClinicalNoteCreate,
  ClinicalNoteDTO,
  ClinicianShareQrDTO,
  DoctorPatientBriefDTO,
  DoctorRosterDTO,
  EncounterCreate,
  EncounterDTO,
  PrescriptionCreate,
  PrescriptionCreatedDTO,
  ProvisionalPatientCreate,
  ProvisionalPatientCreatedDTO,
} from "@/features/doctor-workspace/types";

export interface DoctorWorkspaceApi {
  readonly isMock: boolean;
  getRoster(): Promise<DoctorRosterDTO>;
  getBrief(patientId: string): Promise<DoctorPatientBriefDTO>;
  createEncounter(patientId: string, body: EncounterCreate): Promise<EncounterDTO>;
  createNote(encounterId: string, body: ClinicalNoteCreate): Promise<ClinicalNoteDTO>;
  issuePrescription(patientId: string, body: PrescriptionCreate): Promise<PrescriptionCreatedDTO>;
  registerPatient?(body: ProvisionalPatientCreate): Promise<ProvisionalPatientCreatedDTO>;
  createShareQr?(suggestedCategories?: string[]): Promise<ClinicianShareQrDTO>;
}

/** Who the pharmacist sees on the prescription; Member 2's API takes both names from the request. */
export interface PrescriberIdentity {
  prescriberName: string | null;
  organizationName: string | null;
}

/** Limits of Member 2's `PrescriptionCreate`. Organization names may be longer (200) than it accepts. */
const PRESCRIBER_NAME_MAX = 120;
const ORGANIZATION_NAME_MAX = 160;

export function createLiveDoctorWorkspaceApi(
  ctx: ApiClientContext,
  prescriber: PrescriberIdentity = { prescriberName: null, organizationName: null },
): DoctorWorkspaceApi {
  const post = <T,>(path: string, body: unknown) =>
    apiRequest<T>(path, { method: "POST", body: JSON.stringify(body) }, ctx);
  const id = encodeURIComponent;

  return {
    isMock: false,
    getRoster: () => apiRequest<DoctorRosterDTO>("/workspaces/doctor/patients", {}, ctx),
    getBrief: (patientId) =>
      apiRequest<DoctorPatientBriefDTO>(`/workspaces/doctor/patients/${id(patientId)}/brief`, {}, ctx),
    createEncounter: (patientId, body) => post(`/patients/${id(patientId)}/encounters`, body),
    createNote: (encounterId, body) => post(`/encounters/${id(encounterId)}/notes`, body),
    issuePrescription: (patientId, body) =>
      post(`/patients/${id(patientId)}/prescriptions`, {
        ...body,
        prescriber_name: prescriber.prescriberName?.slice(0, PRESCRIBER_NAME_MAX) ?? null,
        organization_name: prescriber.organizationName?.slice(0, ORGANIZATION_NAME_MAX) ?? null,
      }),
    registerPatient: (body) => post<ProvisionalPatientCreatedDTO>("/patients", body),
    createShareQr: (suggestedCategories) =>
      post<ClinicianShareQrDTO>(
        "/workspaces/doctor/share-qr",
        suggestedCategories ? { suggested_categories: suggestedCategories } : {},
      ),
  };
}
