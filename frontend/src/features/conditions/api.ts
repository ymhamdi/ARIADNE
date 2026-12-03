import { apiRequest, type ApiClientContext } from "@/lib/api-client/client";
import type {
  ConditionCaseCreateInput,
  ConditionCaseDTO,
  ConditionCaseStatus,
} from "@/features/conditions/types";

export async function listPatientConditionCases(
  patientId: string,
  ctx: ApiClientContext,
  status?: ConditionCaseStatus,
): Promise<ConditionCaseDTO[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiRequest<ConditionCaseDTO[]>(`/patients/${patientId}/condition-cases${qs}`, {}, ctx);
}

export async function activateConditionCase(
  patientId: string,
  payload: ConditionCaseCreateInput,
  ctx: ApiClientContext,
): Promise<ConditionCaseDTO> {
  return apiRequest<ConditionCaseDTO>(
    `/patients/${patientId}/condition-cases`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    ctx,
  );
}

export async function updateConditionCaseStatus(
  caseId: string,
  status: ConditionCaseStatus,
  ctx: ApiClientContext,
): Promise<ConditionCaseDTO> {
  return apiRequest<ConditionCaseDTO>(
    `/condition-cases/${caseId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ status }),
    },
    ctx,
  );
}
