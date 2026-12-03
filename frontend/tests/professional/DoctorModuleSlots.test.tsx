import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AIAssistantSlot } from "@/features/ai-assistant";
import { createMockCoordinationApi } from "@/features/care-coordination";
import {
  DoctorPatientWorkspace,
  SYNTHETIC_DOCTOR_IDS,
  createMockDoctorWorkspaceApi,
} from "@/features/doctor-workspace";
import { buildSyntheticBriefs } from "@/features/doctor-workspace/mocks";
import { AuthProvider } from "@/lib/auth/auth-context";
import type { ConditionSlotProps } from "@/lib/types/contracts";

const NOW = new Date("2026-12-02T09:00:00Z");
const { patientA, patientB, clinicId, diabetesCaseId } = SYNTHETIC_DOCTOR_IDS;

type WorkspaceProps = React.ComponentProps<typeof DoctorPatientWorkspace>;

function renderWorkspace(props: Partial<WorkspaceProps> = {}) {
  return render(
    <DoctorPatientWorkspace
      patientId={patientA}
      api={createMockDoctorWorkspaceApi({ now: () => NOW })}
      coordinationApi={createMockCoordinationApi({ viewer: "clinician", now: () => NOW })}
      {...props}
    />,
  );
}

beforeEach(() => {
  // Condition widgets pick their own adapter; the mock one needs no signed-in session.
  vi.stubEnv("NEXT_PUBLIC_USE_MOCKS", "true");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
});

describe("Doctor brief condition slots (Member 1's <ConditionSlotPanel />)", () => {
  it("renders Member 5's and Member 7's panels side by side for a patient with both records", async () => {
    const api = createMockDoctorWorkspaceApi({ now: () => NOW });
    const brief = buildSyntheticBriefs(NOW)[patientA];
    const oncology = {
      ...brief.active_condition_cases[0],
      id: "00000000-0000-4000-8000-0000000ca4ce",
      module_type: "cancer" as const,
    };
    vi.spyOn(api, "getBrief").mockResolvedValue({
      ...brief,
      active_condition_cases: [...brief.active_condition_cases, oncology],
    });
    renderWorkspace({ api });

    const records = await screen.findByRole("region", { name: "Condition records" });
    expect(within(records).getByText("Oncology care")).toBeInTheDocument();
    expect(within(records).getByText("Diabetes care")).toBeInTheDocument();
    expect(within(records).queryByText("Module slot ready")).not.toBeInTheDocument();
  });

  it("falls back to the neutral slot for a module without a registered widget", async () => {
    renderWorkspace({ conditionRenderers: {} });

    expect(await screen.findByText("Diabetes Care Module")).toBeInTheDocument();
    expect(screen.getByText("Module slot ready")).toBeInTheDocument();
  });

  it("hands a registered module widget the clinician view of that record", async () => {
    const seen: ConditionSlotProps[] = [];
    function SyntheticDiabetesWidget(props: ConditionSlotProps) {
      seen.push(props);
      return <p>Synthetic diabetes widget</p>;
    }

    renderWorkspace({ conditionRenderers: { diabetes: SyntheticDiabetesWidget } });

    expect(await screen.findByText("Synthetic diabetes widget")).toBeInTheDocument();
    expect(screen.queryByText("Module slot ready")).not.toBeInTheDocument();
    expect(seen.at(-1)).toMatchObject({
      patientId: patientA,
      caseId: diabetesCaseId,
      moduleType: "diabetes",
      viewerMode: "clinician",
    });
  });
});

describe("Diabetes panel in the doctor brief (Member 7's <DiabetesCasePanel />)", () => {
  it("opens in the clinician view, labelled as synthetic with mock data", async () => {
    renderWorkspace();

    expect(await screen.findByText("Glycemic trends, target ranges, and HbA1c history")).toBeInTheDocument();
    expect(screen.getByText("Synthetic mock data")).toBeInTheDocument();
    expect(await screen.findByText("80 – 130 mg/dL")).toBeInTheDocument();
    expect(screen.getByText("Record a glucose reading (clinician entry)")).toBeInTheDocument();
    expect(screen.queryByText("Module slot ready")).not.toBeInTheDocument();
  });

  it("lets the doctor set the fasting target and monitoring plan", async () => {
    renderWorkspace();

    fireEvent.click(await screen.findByRole("button", { name: "Edit target range & plan" }));
    fireEvent.change(screen.getByLabelText("Fasting target max (mg/dL)"), { target: { value: "140" } });
    fireEvent.change(screen.getByLabelText("Monitoring instructions"), {
      target: { value: "Synthetic: fasting check every morning." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save monitoring plan" }));

    expect(await screen.findByText("80 – 140 mg/dL")).toBeInTheDocument();
    expect(screen.getByText("Synthetic: fasting check every morning.")).toBeInTheDocument();
  });

  it("is not rendered, and asks the server for nothing, when no diabetes record is in scope", async () => {
    vi.stubEnv("NEXT_PUBLIC_USE_MOCKS", "false");
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    renderWorkspace({ patientId: patientB });

    expect(await screen.findByText("Hedi Synthetic")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Condition records" })).not.toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("uses the doctor's session live, and a refusal leaves the rest of the brief readable", async () => {
    vi.stubEnv("NEXT_PUBLIC_USE_MOCKS", "false");
    window.sessionStorage.setItem(
      "waselcare_session_v1",
      JSON.stringify({
        user: { id: "synthetic-doctor", display_name: "Dr Amel Synthetic" },
        accessToken: "synthetic-token",
        memberships: [],
        workspace: { role: "clinician", organizationId: clinicId, organizationName: "Synthetic Clinic" },
      }),
    );
    const fetchSpy = vi.fn<typeof fetch>(async () =>
      Response.json(
        { error: { code: "ACCESS_DENIED_SCOPE", message: "Outside care scope", details: {} } },
        { status: 403 },
      ),
    );
    vi.stubGlobal("fetch", fetchSpy);
    render(
      <AuthProvider>
        <DoctorPatientWorkspace
          patientId={patientA}
          api={createMockDoctorWorkspaceApi({ now: () => NOW })}
          coordinationApi={createMockCoordinationApi({ viewer: "clinician", now: () => NOW })}
        />
      </AuthProvider>,
    );

    expect(await screen.findByText("Access restricted")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Allergies" })).toHaveTextContent("Penicillin");
    expect(fetchSpy).toHaveBeenCalled();
    for (const [url, init] of fetchSpy.mock.calls) {
      expect(String(url)).toContain(`/condition-cases/${diabetesCaseId}/diabetes/`);
      const headers = init?.headers as Headers;
      expect(headers.get("Authorization")).toBe("Bearer synthetic-token");
      expect(headers.get("X-Active-Role")).toBe("clinician");
      expect(headers.get("X-Organization-Id")).toBe(clinicId);
    }
  });
});

describe("AI assistant tab (Member 6)", () => {
  it("says the assistant is not connected when the page passes none (mock mode)", async () => {
    renderWorkspace({ initialTab: "ai" });

    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(screen.getByText(/needs the live backend/)).toBeInTheDocument();
  });

  it("renders Member 6's assistant as drafts without calling the AI until the doctor asks", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    renderWorkspace({
      aiAssistant: <AIAssistantSlot patientId={patientA} viewerRole="clinician" apiContext={{}} />,
    });
    fireEvent.click(await screen.findByRole("button", { name: "AI assistant" }));

    expect(screen.getByText(/Everything here is an AI draft/)).toBeInTheDocument();
    expect(screen.getByText("Consultation Preparation & Follow-Up Flags")).toBeInTheDocument();
    expect(screen.getByText("Clinical Handover Draft")).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("warns that answers are sample data while the AI module does not read patient records", async () => {
    renderWorkspace({
      initialTab: "ai",
      aiAssistant: <p>Synthetic AI slot</p>,
      aiUsesSampleData: true,
    });

    expect(await screen.findByText("Sample data only")).toBeInTheDocument();
    expect(screen.getByText(/Do not use them for this patient/)).toBeInTheDocument();
    expect(screen.getByText("Synthetic AI slot")).toBeInTheDocument();
  });

  it("keeps the AI out of the overview tab", async () => {
    renderWorkspace({ aiAssistant: <p>Synthetic AI slot</p> });

    expect(await screen.findByText("Salma Synthetic")).toBeInTheDocument();
    expect(screen.queryByText("Synthetic AI slot")).not.toBeInTheDocument();
  });
});
