import { afterEach, describe, expect, it, vi } from "vitest";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticDocuments,
  createLiveDocumentVaultApi,
  createMockDocumentVaultApi,
  itemsOf,
} from "@/features/document-vault";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const CTX = { accessToken: "jwt_tok", activeRole: "patient" as const };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

type FetchSpy = { mock: { calls: Parameters<typeof fetch>[] } };

function lastCall(spy: FetchSpy) {
  const [url, init] = (spy.mock.calls.at(-1) ?? []) as [string, RequestInit | undefined];
  return { url: new URL(String(url)), init: init ?? {}, headers: (init?.headers ?? new Headers()) as Headers };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("createLiveDocumentVaultApi", () => {
  it("lists documents with the patient context and accepts either list shape", async () => {
    const docs = buildSyntheticDocuments();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json({ items: docs, total: 3, limit: 100, offset: 0, has_more: false }))
      .mockResolvedValueOnce(json(docs));
    const api = createLiveDocumentVaultApi(CTX);

    expect(await api.listDocuments(PATIENT_ID)).toHaveLength(3);
    const { url, init, headers } = lastCall(fetchMock);
    expect(url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/documents$`));
    expect(url.searchParams.get("limit")).toBe("100");
    expect(init.method).toBe("GET");
    expect(headers.get("Authorization")).toBe("Bearer jwt_tok");
    expect(headers.get("X-Active-Role")).toBe("patient");

    expect(await api.listDocuments(PATIENT_ID)).toHaveLength(3);
  });

  it("uploads as multipart form data without forcing a JSON content type", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(json({ document_id: "d1", job_id: "j1", status: "queued" }, 202));
    const file = new File(["%PDF"], "a.pdf", { type: "application/pdf" });

    const accepted = await createLiveDocumentVaultApi(CTX).uploadDocument(PATIENT_ID, {
      file,
      document_type: "lab_report",
      title: "  Lab  ",
      document_date: "2026-11-30",
    });

    expect(accepted.status).toBe("queued");
    const { url, init, headers } = lastCall(fetchMock);
    expect(url.pathname).toMatch(new RegExp(`/patients/${PATIENT_ID}/documents$`));
    expect(init.method).toBe("POST");
    expect(headers.get("Content-Type")).toBeNull();
    const body = init.body as FormData;
    expect(body.get("file")).toBe(file);
    expect(body.get("document_type")).toBe("lab_report");
    expect(body.get("title")).toBe("Lab");
    expect(body.get("document_date")).toBe("2026-11-30");
  });

  it("lists extractions and posts reviews to the contract paths", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json([]))
      .mockResolvedValueOnce(json({ id: "f1" }));
    const api = createLiveDocumentVaultApi(CTX);

    await api.listExtractions("doc-1");
    expect(lastCall(fetchMock).url.pathname).toMatch(/\/documents\/doc-1\/extractions$/);

    await api.reviewFact("fact-1", { decision: "corrected", corrected_value_json: { dose_text: "1000 mg" } });
    const { url, init } = lastCall(fetchMock);
    expect(url.pathname).toMatch(/\/extractions\/fact-1\/review$/);
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({
      decision: "corrected",
      corrected_value_json: { dose_text: "1000 mg" },
    });
  });

  it("downloads original files as an authenticated Blob (D7)", async () => {
    // Plain bytes, as from the server: on Node 22 `Response` does not recognise jsdom's `Blob` and
    // would send the text "[object Blob]" instead.
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response("%PDF-1.4", { status: 200, headers: { "Content-Type": "application/pdf" } }),
      );
    const api = createLiveDocumentVaultApi(CTX);

    expect(api.canOpenOriginal).toBe(true);
    const result = await api.openOriginal("doc-1");
    expect(result.type).toBe("application/pdf");
    expect(await result.text()).toBe("%PDF-1.4");

    const { url, init, headers } = lastCall(fetchMock);
    expect(url.pathname).toMatch(/\/documents\/doc-1\/download$/);
    expect(init.method).toBe("GET");
    expect(headers.get("Authorization")).toBe("Bearer jwt_tok");
    expect(headers.get("X-Active-Role")).toBe("patient");
  });

  it("normalizes backend latest_job status and section_label fields", async () => {
    const docs = buildSyntheticDocuments().map(({ job_status, ...rest }) => ({
      ...rest,
      latest_job: { status: job_status },
    }));
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(json(docs))
      .mockResolvedValueOnce(
        json([
          {
            id: "f1",
            document_id: "d1",
            job_id: "j1",
            fact_category: "allergies",
            field_path: "allergies[0]",
            extracted_value_json: { substance: "Penicillin" },
            confidence: null,
            review_status: "ai_extracted",
            source_reference: {
              document_id: "d1",
              page_number: 2,
              section_label: "Allergies",
              text_span: "Penicillin rash",
            },
          },
        ]),
      );

    const api = createLiveDocumentVaultApi(CTX);
    const list = await api.listDocuments(PATIENT_ID);
    expect(list[0].job_status).toBe(buildSyntheticDocuments()[0].job_status);

    const facts = await api.listExtractions("d1");
    expect(facts[0].confidence).toBe(0);
    expect(facts[0].source_reference?.section).toBe("Allergies");
  });
});

describe("createMockDocumentVaultApi", () => {
  it("is labelled, mirrors server validation and allows only one review per fact", async () => {
    const api = createMockDocumentVaultApi();
    expect(api.isMock).toBe(true);
    await expect(
      api.uploadDocument(PATIENT_ID, {
        file: new File(["x"], "x.txt", { type: "text/plain" }),
        document_type: "other",
      }),
    ).rejects.toMatchObject({ status: 415 });

    const [first] = await api.listExtractions(buildSyntheticDocuments()[0].id);
    expect(first.review_status).toBe("ai_extracted");
    await api.reviewFact(first.id, { decision: "confirmed" });
    await expect(api.reviewFact(first.id, { decision: "rejected" })).rejects.toMatchObject({
      code: "INVALID_STATE_TRANSITION",
    });
  });

  it("refuses other patients", async () => {
    await expect(
      createMockDocumentVaultApi().listDocuments("00000000-0000-4000-8000-00000000ffff"),
    ).rejects.toMatchObject({ status: 403 });
  });
});

describe("itemsOf", () => {
  it("reads both a plain array and a pagination envelope", () => {
    expect(itemsOf([1, 2])).toEqual([1, 2]);
    expect(itemsOf({ items: [3], total: 1, limit: 20, offset: 0, has_more: false })).toEqual([3]);
  });
});
