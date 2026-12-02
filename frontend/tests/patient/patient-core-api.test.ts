import { afterEach, describe, expect, it, vi } from "vitest";
import {
  buildSyntheticSummary,
  createLivePatientCoreApi,
  createMockPatientCoreApi,
  SYNTHETIC_PATIENT_IDS,
} from "@/features/patient-dashboard";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;

afterEach(() => {
  vi.restoreAllMocks();
});

describe("createLivePatientCoreApi", () => {
  it("calls GET /patients/{id}/summary with the patient context headers", async () => {
    const summary = buildSyntheticSummary(new Date("2026-12-01T10:00:00Z"));
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(summary), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const api = createLivePatientCoreApi({ accessToken: "jwt_tok", activeRole: "patient" });
    const result = await api.getSummary(PATIENT_ID);

    expect(api.isMock).toBe(false);
    expect(result.patient.id).toBe(PATIENT_ID);
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(String(url)).toMatch(new RegExp(`/patients/${PATIENT_ID}/summary$`));
    expect(init?.method).toBe("GET");
    const headers = init?.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt_tok");
    expect(headers.get("X-Active-Role")).toBe("patient");
  });

  it("surfaces contract errors as WaselCareApiError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "ACCESS_DENIED_RELATIONSHIP",
            message: "No relationship.",
            details: {},
            request_id: "req_1",
            timestamp: "2026-12-01T10:00:00Z",
          },
        }),
        { status: 403, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(createLivePatientCoreApi({}).getSummary(PATIENT_ID)).rejects.toMatchObject({
      status: 403,
      code: "ACCESS_DENIED_RELATIONSHIP",
    });
  });
});

describe("createMockPatientCoreApi", () => {
  it("is labelled as a mock and refuses other patients like the server would", async () => {
    const api = createMockPatientCoreApi();
    expect(api.isMock).toBe(true);
    await expect(api.getSummary("00000000-0000-4000-8000-00000000ffff")).rejects.toMatchObject({
      status: 403,
      code: "ACCESS_DENIED_RELATIONSHIP",
    });
  });

  it("returns a fresh copy so callers cannot mutate the fixture", async () => {
    const api = createMockPatientCoreApi();
    const first = await api.getSummary(PATIENT_ID);
    first.allergies.length = 0;
    const second = await api.getSummary(PATIENT_ID);
    expect(second.allergies.length).toBeGreaterThan(0);
  });
});
