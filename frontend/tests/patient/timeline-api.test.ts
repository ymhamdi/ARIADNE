import { afterEach, describe, expect, it, vi } from "vitest";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import { createLiveTimelineApi, createMockTimelineApi, timelineSearchParams } from "@/features/timeline";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;

function okPage() {
  return new Response(JSON.stringify({ items: [], total: 0, limit: 20, offset: 40, has_more: false }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("createLiveTimelineApi", () => {
  it("sends the endpoint, query parameters and request context", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(okPage());
    const api = createLiveTimelineApi({ accessToken: "jwt_tok", activeRole: "patient" });

    await api.listEvents(PATIENT_ID, {
      category: "cancer",
      conditionCaseId: "00000000-0000-4000-8000-0000000ca5e1",
      limit: 20,
      offset: 40,
    });

    const [url, init] = fetchMock.mock.calls[0] ?? [];
    const parsed = new URL(String(url));
    expect(parsed.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/timeline$`));
    expect(parsed.searchParams.get("category")).toBe("cancer");
    expect(parsed.searchParams.get("condition_case_id")).toBe("00000000-0000-4000-8000-0000000ca5e1");
    expect(parsed.searchParams.get("limit")).toBe("20");
    expect(parsed.searchParams.get("offset")).toBe("40");
    expect(init?.method).toBe("GET");
    const headers = init?.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt_tok");
    expect(headers.get("X-Active-Role")).toBe("patient");
    expect(api.isMock).toBe(false);
  });

  it("omits the category parameter for the unfiltered timeline", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(okPage());
    await createLiveTimelineApi({}).listEvents(PATIENT_ID, { limit: 20, offset: 0 });
    const parsed = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(parsed.searchParams.has("category")).toBe(false);
    expect(parsed.searchParams.get("offset")).toBe("0");
  });

  it("never asks for more than the contract's maximum page size", () => {
    expect(timelineSearchParams({ limit: 500 }).get("limit")).toBe("100");
  });
});

describe("createMockTimelineApi", () => {
  it("is labelled as a mock, paginates like the server and refuses other patients", async () => {
    const api = createMockTimelineApi();
    expect(api.isMock).toBe(true);
    const page = await api.listEvents(PATIENT_ID, { limit: 5, offset: 5 });
    expect(page.items).toHaveLength(5);
    expect(page.offset).toBe(5);
    expect(page.has_more).toBe(true);
    await expect(api.listEvents("00000000-0000-4000-8000-00000000ffff")).rejects.toMatchObject({
      status: 403,
    });
  });

  it("never emits unconfirmed AI extractions, like the real projection", async () => {
    const page = await createMockTimelineApi().listEvents(PATIENT_ID, { limit: 100 });
    expect(page.items.some((e) => e.verification_status === "ai_extracted")).toBe(false);
  });
});
