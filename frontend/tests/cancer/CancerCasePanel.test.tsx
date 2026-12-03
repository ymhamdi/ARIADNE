import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CancerCasePanel } from "@/features/cancer";
import { createLiveCancerApi, type CancerApi } from "@/features/cancer/api";
import { buildSyntheticSnapshot, createMockCancerApi } from "@/features/cancer/mocks";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ConditionSlotProps } from "@/lib/types/contracts";

const CASE_ID = "00000000-0000-4000-8000-0000000ca5e1";

function slotProps(overrides: Partial<ConditionSlotProps> = {}): ConditionSlotProps {
  return {
    patientId: "00000000-0000-4000-8000-0000000000a1",
    caseId: CASE_ID,
    moduleType: "cancer",
    viewerMode: "patient",
    canEdit: true,
    ...overrides,
  };
}

function mockApi(reporterRole: "patient" | "caregiver" | "clinician" = "patient"): CancerApi {
  return createMockCancerApi({ reporterRole, snapshot: buildSyntheticSnapshot(CASE_ID) });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("<CancerCasePanel /> — patient symptom logging", () => {
  it("logs a side effect with a 1–5 grade and shows it as self-reported", async () => {
    const api = mockApi("patient");
    const createSpy = vi.spyOn(api, "createSymptom");
    render(<CancerCasePanel {...slotProps()} api={api} />);

    await screen.findByText("Synthetic breast carcinoma (demo)");
    const form = screen.getByRole("form", { name: "Log a side effect" });
    fireEvent.change(within(form).getByLabelText("Side effect"), { target: { value: "Mouth sores" } });
    fireEvent.change(within(form).getByLabelText("Severity grade"), { target: { value: "3" } });
    fireEvent.click(within(form).getByRole("button", { name: "Log side effect" }));

    expect(await screen.findByText("Side effect logged.")).toBeInTheDocument();
    expect(createSpy).toHaveBeenCalledWith(CASE_ID, {
      symptom_name: "Mouth sores",
      severity_grade: 3,
      onset_at: null,
      patient_note: null,
    });
    // The client never sends a provenance claim; the server derives it.
    expect(createSpy.mock.calls[0][1]).not.toHaveProperty("verification_status");

    const list = screen.getByRole("list", { name: "Logged side effects" });
    const newItem = within(list).getByText("Mouth sores").closest("li") as HTMLElement;
    expect(within(newItem).getByText("Self-Reported")).toBeInTheDocument();
    expect(within(newItem).getByText("Grade 3")).toBeInTheDocument();
    expect(within(newItem).getByText(/Reported by patient/)).toBeInTheDocument();
  });

  it("only offers severity grades 1 to 5", async () => {
    render(<CancerCasePanel {...slotProps()} api={mockApi()} />);
    const select = await screen.findByLabelText("Severity grade");
    const values = Array.from((select as HTMLSelectElement).options).map((o) => o.value);
    expect(values).toEqual(["", "1", "2", "3", "4", "5"]);
  });

  it("requires a side effect name and grade before calling the API", async () => {
    const api = mockApi();
    const createSpy = vi.spyOn(api, "createSymptom");
    render(<CancerCasePanel {...slotProps()} api={api} />);
    fireEvent.click(await screen.findByRole("button", { name: "Log side effect" }));
    expect(
      await screen.findByText("Enter the side effect and choose a severity grade from 1 to 5."),
    ).toBeInTheDocument();
    expect(createSpy).not.toHaveBeenCalled();
  });

  it("shows a permission message when the server rejects the report with 403", async () => {
    const api = mockApi();
    vi.spyOn(api, "createSymptom").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Not permitted", {}, "req_1"),
    );
    render(<CancerCasePanel {...slotProps({ viewerMode: "caregiver" })} api={api} />);
    const form = await screen.findByRole("form", { name: "Log a side effect on the patient's behalf" });
    fireEvent.change(within(form).getByLabelText("Side effect"), { target: { value: "Nausea" } });
    fireEvent.change(within(form).getByLabelText("Severity grade"), { target: { value: "2" } });
    fireEvent.click(within(form).getByRole("button", { name: "Log side effect" }));
    expect(
      await screen.findByText("You are not permitted to log side effects for this patient."),
    ).toBeInTheDocument();
  });

  it("hides clinician protocol references from the patient view", async () => {
    render(<CancerCasePanel {...slotProps()} api={mockApi()} />);
    await screen.findByText("Synthetic regimen A (demo)");
    expect(screen.queryByText(/Protocol reference/)).not.toBeInTheDocument();
  });
});

describe("<CancerCasePanel /> — clinician treatment view", () => {
  it("shows regimen, cycle and session progress with provenance and no log form", async () => {
    render(<CancerCasePanel {...slotProps({ viewerMode: "clinician", canEdit: false })} api={mockApi("clinician")} />);

    expect(await screen.findByText("Synthetic regimen A (demo)")).toBeInTheDocument();
    expect(screen.getByText(/1 of 4 planned cycles completed/)).toBeInTheDocument();
    expect(screen.getByText("Protocol reference: SYN-PROTOCOL-001")).toBeInTheDocument();
    expect(screen.getByText("Oncology case overview")).toBeInTheDocument();

    const cycle2 = screen.getByRole("listitem", { name: "Cycle 2" });
    expect(within(cycle2).getByText("In progress")).toBeInTheDocument();
    expect(within(cycle2).getByText("Status unknown — pending confirmation")).toBeInTheDocument();
    expect(within(cycle2).getByText("Scheduled")).toBeInTheDocument();
    expect(within(screen.getByRole("listitem", { name: "Cycle 1" })).getAllByText("Completed")).toHaveLength(2);

    // Self-reported and clinician-verified records never look identical.
    expect(screen.getAllByText("Clinician Verified").length).toBeGreaterThan(0);
    expect(screen.getByText("Self-Reported")).toBeInTheDocument();

    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("frames past-due pending follow-ups as unknown, never as missed or non-compliant", async () => {
    render(<CancerCasePanel {...slotProps({ viewerMode: "clinician", canEdit: false })} api={mockApi()} />);
    expect(
      await screen.findByText("Follow-up status unknown — pending confirmation"),
    ).toBeInTheDocument();
    expect(screen.getByText("Result pending")).toBeInTheDocument();
    expect(screen.getByText("Result received")).toBeInTheDocument();
    expect(screen.queryByText(/overdue|missed|non-?complian/i)).not.toBeInTheDocument();
  });

  it("never displays dosing information", async () => {
    render(<CancerCasePanel {...slotProps({ viewerMode: "clinician" })} api={mockApi()} />);
    await screen.findByText("Synthetic regimen A (demo)");
    expect(screen.queryByText(/\bdos(e|es|age|ing)\b/i)).not.toBeInTheDocument();
  });

  it("shows a pending state when no oncology profile has been recorded", async () => {
    const snapshot = { ...buildSyntheticSnapshot(CASE_ID), profile: null, plans: [], sessions: [] };
    render(<CancerCasePanel {...slotProps({ viewerMode: "clinician" })} api={createMockCancerApi({ snapshot })} />);
    expect(
      await screen.findByText("Oncology profile pending — not yet recorded by the oncology team."),
    ).toBeInTheDocument();
    expect(screen.getByText("No treatment cycles recorded yet.")).toBeInTheDocument();
  });
});

describe("<CancerCasePanel /> — access & errors", () => {
  it("renders an access-restricted notice (and no records) on 403", async () => {
    const api: CancerApi = {
      isMock: false,
      loadCase: vi.fn().mockRejectedValue(
        new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Outside scope", {}, "req_403"),
      ),
      createSymptom: vi.fn(),
    };
    render(<CancerCasePanel {...slotProps({ viewerMode: "caregiver" })} api={api} />);
    expect(await screen.findByText("Access restricted")).toBeInTheDocument();
    expect(screen.queryByText("Side effects")).not.toBeInTheDocument();
  });

  it("labels synthetic mock data honestly", async () => {
    render(<CancerCasePanel {...slotProps()} api={mockApi()} />);
    expect(await screen.findByText("Synthetic mock data")).toBeInTheDocument();
  });

  it("refuses to render for a non-cancer slot", () => {
    render(<CancerCasePanel {...slotProps({ moduleType: "diabetes" })} api={mockApi()} />);
    expect(screen.getByText(/received a non-cancer case/)).toBeInTheDocument();
  });
});

describe("live cancer API adapter", () => {
  function jsonResponse(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  }
  const emptyPage = { items: [], total: 0, limit: 100, offset: 0, has_more: false };

  it("calls the contract endpoints with context headers and treats an unrecorded profile as pending", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/profile")) {
        return jsonResponse(
          {
            error: {
              code: "RESOURCE_NOT_FOUND",
              message: "Oncology profile has not been recorded by a clinician yet.",
              details: { reason: "profile_not_recorded" },
              request_id: "req_p",
              timestamp: "2026-12-01T10:00:00Z",
            },
          },
          404,
        );
      }
      return jsonResponse(emptyPage);
    });

    const api = createLiveCancerApi({ accessToken: "jwt_tok", activeRole: "clinician", organizationId: "org_1" });
    const snapshot = await api.loadCase(CASE_ID);
    expect(snapshot).toEqual({ profile: null, plans: [], sessions: [], symptoms: [], followUps: [] });

    const urls = fetchMock.mock.calls.map(([input]) => String(input).replace(/^.*\/api\/v1/, ""));
    const base = `/condition-cases/${CASE_ID}/cancer`;
    expect(urls.sort()).toEqual(
      [
        `${base}/follow-ups?limit=100`,
        `${base}/profile`,
        `${base}/symptoms?limit=100`,
        `${base}/treatment-plans?limit=100`,
        `${base}/treatment-sessions?limit=100`,
      ].sort(),
    );
    const headers = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt_tok");
    expect(headers.get("X-Active-Role")).toBe("clinician");
    expect(headers.get("X-Organization-Id")).toBe("org_1");
  });

  it("propagates a 403 on load as a WaselCareApiError", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
      jsonResponse(
        {
          error: {
            code: "ACCESS_DENIED_SCOPE",
            message: "Pharmacists have prescription verification access only.",
            details: {},
            request_id: "req_x",
            timestamp: "2026-12-01T10:00:00Z",
          },
        },
        403,
      ),
    );
    const api = createLiveCancerApi({ accessToken: "t", activeRole: "pharmacist", organizationId: "o" });
    await expect(api.loadCase(CASE_ID)).rejects.toMatchObject({ status: 403, code: "ACCESS_DENIED_SCOPE" });
  });

  it("POSTs a symptom body without any provenance field", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async () => jsonResponse({}, 201));
    const api = createLiveCancerApi({ accessToken: "t", activeRole: "patient" });
    await api.createSymptom(CASE_ID, { symptom_name: "Fatigue", severity_grade: 2 });
    const [input, init] = fetchMock.mock.calls[0];
    expect(String(input)).toMatch(new RegExp(`/condition-cases/${CASE_ID}/cancer/symptoms$`));
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ symptom_name: "Fatigue", severity_grade: 2 });
  });
});

describe("mock adapter", () => {
  it("derives provenance from the emulated reporter role", async () => {
    const clinicianApi = mockApi("clinician");
    const created = await clinicianApi.createSymptom(CASE_ID, { symptom_name: "Rash", severity_grade: 1 });
    expect(created.verification_status).toBe("clinician_verified");
    await waitFor(async () => {
      const snapshot = await clinicianApi.loadCase(CASE_ID);
      expect(snapshot.symptoms[0].symptom_name).toBe("Rash");
    });
  });
});
