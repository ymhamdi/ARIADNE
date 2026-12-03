import { afterEach, describe, expect, it, vi } from "vitest";
import { createLiveCareApi, SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticMedications,
  buildSyntheticPrescriptions,
  cleanMedicationInput,
  createLiveMedicationsApi,
  createMockMedicationsApi,
} from "@/features/patient-medications";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const CTX = { accessToken: "jwt_tok", activeRole: "patient" as const };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function page<T>(items: T[]) {
  return { items, total: items.length, limit: 100, offset: 0, has_more: false };
}

type FetchSpy = { mock: { calls: Parameters<typeof fetch>[] } };

function lastCall(spy: FetchSpy) {
  const [url, init] = (spy.mock.calls.at(-1) ?? []) as [string, RequestInit | undefined];
  return { url: new URL(String(url)), init: init ?? {}, headers: (init?.headers ?? new Headers()) as Headers };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("createLiveMedicationsApi", () => {
  it("lists medicines and prescriptions for the patient, accepting either list shape", async () => {
    const meds = buildSyntheticMedications();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json(page(meds)))
      .mockResolvedValueOnce(json(buildSyntheticPrescriptions()));
    const api = createLiveMedicationsApi(CTX);

    expect(await api.listMedications(PATIENT_ID)).toHaveLength(meds.length);
    let call = lastCall(fetchMock);
    expect(call.url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/medications$`));
    expect(call.init.method).toBe("GET");
    expect(call.headers.get("Authorization")).toBe("Bearer jwt_tok");

    expect(await api.listPrescriptions(PATIENT_ID)).toHaveLength(4);
    call = lastCall(fetchMock);
    expect(call.url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/prescriptions$`));
  });

  it("posts a trimmed body with no empty fields and no verification status", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(json(buildSyntheticMedications()[4], 201));
    await createLiveMedicationsApi(CTX).addMedication(PATIENT_ID, {
      drug_name: "  Paracetamol ",
      dose_text: " 500 mg ",
      frequency: "",
      route: "   ",
    });
    const { url, init } = lastCall(fetchMock);
    expect(url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/medications$`));
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({ drug_name: "Paracetamol", dose_text: "500 mg" });
  });

  it("the mock records a patient entry as self-reported and refuses other patients", async () => {
    const api = createMockMedicationsApi();
    const created = await api.addMedication(PATIENT_ID, { drug_name: "Vitamin D" });
    expect(created.provenance.verification_status).toBe("self_reported");
    expect(created.provenance.source_type).toBe("patient_input");
    await expect(api.listMedications("00000000-0000-4000-8000-000000000000")).rejects.toMatchObject({ status: 403 });
    expect(cleanMedicationInput({ drug_name: " x ", route: "" })).toEqual({ drug_name: "x" });
  });
});

describe("createLiveCareApi", () => {
  it("calls Member 4's care-task and appointment endpoints", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json(page([])))
      .mockResolvedValueOnce(json({ id: "t1", status: "completed" }))
      .mockResolvedValueOnce(json(page([])));
    const api = createLiveCareApi(CTX);

    await api.listCareTasks(PATIENT_ID);
    let call = lastCall(fetchMock);
    expect(call.url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/care-tasks$`));
    expect(call.url.searchParams.get("limit")).toBe("100");

    await api.updateCareTask("t1", { status: "completed", status_note: "ok" });
    call = lastCall(fetchMock);
    expect(call.url.pathname).toMatch(/\/care-tasks\/t1$/);
    expect(call.init.method).toBe("PATCH");
    expect(JSON.parse(String(call.init.body))).toEqual({ status: "completed", status_note: "ok" });

    await api.listAppointments(PATIENT_ID, { upcoming: true });
    call = lastCall(fetchMock);
    expect(call.url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/appointments$`));
    expect(call.url.searchParams.get("upcoming")).toBe("true");
  });
});
