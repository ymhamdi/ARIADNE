import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AIAssistantSlot } from "@/features/ai-assistant";
import { createMockCoordinationApi } from "@/features/care-coordination";
import {
  DoctorPatientWorkspace,
  SYNTHETIC_DOCTOR_IDS,
  createMockDoctorWorkspaceApi,
} from "@/features/doctor-workspace";
import type { ConditionSlotProps } from "@/lib/types/contracts";

const NOW = new Date("2026-12-02T09:00:00Z");
const { patientA, diabetesCaseId } = SYNTHETIC_DOCTOR_IDS;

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

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Doctor brief condition slots (Member 1's <ConditionSlotPanel />)", () => {
  it("shows the shared slot for each active condition record until a module registers", async () => {
    renderWorkspace();

    expect(await screen.findByText("Diabetes Care Module")).toBeInTheDocument();
    expect(screen.getByText("Module slot ready")).toBeInTheDocument();
    expect(screen.queryByText("Oncology Care Module")).not.toBeInTheDocument();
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

    expect(await screen.findByText("Diabetes Care Module")).toBeInTheDocument();
    expect(screen.queryByText("Synthetic AI slot")).not.toBeInTheDocument();
  });
});
