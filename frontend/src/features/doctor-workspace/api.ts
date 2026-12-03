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
  DoctorPatientBriefDTO,
  DoctorRosterDTO,
  EncounterCreate,
  EncounterDTO,
  PrescriptionCreate,
  PrescriptionIssuedDTO,
  ProvisionalPatientCreate,
  ProvisionalPatientCreatedDTO,
} from "@/features/doctor-workspace/types";

export interface DoctorWorkspaceApi {
  readonly isMock: boolean;
  getRoster(): Promise<DoctorRosterDTO>;
  getBrief(patientId: string): Promise<DoctorPatientBriefDTO>;
  createEncounter(patientId: string, body: EncounterCreate): Promise<EncounterDTO>;
  createNote(encounterId: string, body: ClinicalNoteCreate): Promise<ClinicalNoteDTO>;
  issuePrescription(patientId: string, body: PrescriptionCreate): Promise<PrescriptionIssuedDTO>;
  registerPatient?(body: ProvisionalPatientCreate): Promise<ProvisionalPatientCreatedDTO>;
}

export function createLiveDoctorWorkspaceApi(ctx: ApiClientContext): DoctorWorkspaceApi {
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
    issuePrescription: (patientId, body) => post(`/patients/${id(patientId)}/prescriptions`, body),
    registerPatient: (body) => post<ProvisionalPatientCreatedDTO>("/patients", body),
  };
}
