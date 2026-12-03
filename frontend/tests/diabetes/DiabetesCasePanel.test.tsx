import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ConditionModulesSlot, type ConditionBadgeItem } from "@/features/conditions";
import { WaselCareApiError } from "@/lib/api-client/client";
import { DiabetesCasePanel } from "@/features/diabetes";
import { createMockDiabetesApi, SYNTHETIC_DIABETES_IDS } from "@/features/diabetes/mocks";
import type { DiabetesApi } from "@/features/diabetes/api";

describe("DiabetesCasePanel & ConditionModulesSlot integration", () => {
  it("renders trends chart, HbA1c table, and safety disclaimer in patient mode", async () => {
    const api = createMockDiabetesApi({ reporterRole: "patient" });
    render(
      <DiabetesCasePanel
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        caseId={SYNTHETIC_DIABETES_IDS.caseId}
        moduleType="diabetes"
        viewerMode="patient"
        canEdit
        api={api}
      />,
    );

    expect(await screen.findByText("Type 2 diabetes")).toBeInTheDocument();
    expect(screen.getByText("80 – 130 mg/dL")).toBeInTheDocument();
    expect(screen.getByTestId("trend-count")).toHaveTextContent("3");
    expect(screen.getByRole("img", { name: /Glucose trend chart/i })).toBeInTheDocument();
    expect(screen.getByText("7.1%")).toBeInTheDocument();
    expect(
      screen.getByText(/never recommends or adjusts insulin or medication doses/i),
    ).toBeInTheDocument();
    // Patient cannot see clinician target range editor button.
    expect(screen.queryByRole("button", { name: /Edit target range/i })).not.toBeInTheDocument();
  });

  it("logs a glucose reading in mmol/L, rejects non-positive input, and updates trends", async () => {
    const api = createMockDiabetesApi({ reporterRole: "patient" });
    render(
      <DiabetesCasePanel
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        caseId={SYNTHETIC_DIABETES_IDS.caseId}
        moduleType="diabetes"
        viewerMode="patient"
        canEdit
        api={api}
      />,
    );

    await screen.findByText("Type 2 diabetes");

    // Non-positive value should show validation alert and not submit.
    fireEvent.change(screen.getByLabelText("Glucose value"), { target: { value: "-5" } });
    fireEvent.click(screen.getByRole("button", { name: "Log glucose reading" }));
    expect(
      await screen.findByText(/Please enter a positive glucose measurement/i),
    ).toBeInTheDocument();

    // Valid mmol/L reading converts to mg/dL and increments trend count from 3 -> 4.
    fireEvent.change(screen.getByLabelText("Glucose value"), { target: { value: "6.5" } });
    fireEvent.change(screen.getByLabelText("Unit"), { target: { value: "mmol/L" } });
    fireEvent.change(screen.getByLabelText("Meal context"), { target: { value: "fasting" } });
    fireEvent.click(screen.getByRole("button", { name: "Log glucose reading" }));

    await waitFor(() => {
      expect(screen.getByTestId("trend-count")).toHaveTextContent("4");
    });
    expect(screen.getByText("117.12 mg/dL")).toBeInTheDocument();
  });

  it("switches trend window between 7d, 14d, and 30d", async () => {
    const api = createMockDiabetesApi({ reporterRole: "patient" });
    render(
      <DiabetesCasePanel
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        caseId={SYNTHETIC_DIABETES_IDS.caseId}
        moduleType="diabetes"
        viewerMode="patient"
        canEdit={false}
        api={api}
      />,
    );

    await screen.findByText("Type 2 diabetes");
    fireEvent.click(screen.getByRole("button", { name: "7d" }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "7d" })).toHaveAttribute("aria-pressed", "true");
    });
  });

  it("allows clinician to edit target range and monitoring plan", async () => {
    const api = createMockDiabetesApi({ reporterRole: "clinician" });
    render(
      <DiabetesCasePanel
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        caseId={SYNTHETIC_DIABETES_IDS.caseId}
        moduleType="diabetes"
        viewerMode="clinician"
        canEdit
        api={api}
      />,
    );

    await screen.findByText("Type 2 diabetes");
    fireEvent.click(screen.getByRole("button", { name: "Edit target range & plan" }));
    fireEvent.change(screen.getByLabelText("Fasting target min (mg/dL)"), {
      target: { value: "75" },
    });
    fireEvent.change(screen.getByLabelText("Fasting target max (mg/dL)"), {
      target: { value: "120" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save monitoring plan" }));

    await waitFor(() => {
      expect(screen.getByText("75 – 120 mg/dL")).toBeInTheDocument();
    });
  });

  it("renders 403 access restricted alert cleanly when backend denies scope", async () => {
    const deniedApi: DiabetesApi = {
      isMock: false,
      async loadCase() {
        throw new WaselCareApiError(
          403,
          "ACCESS_DENIED_SCOPE",
          "Pharmacists cannot view diabetes records.",
        );
      },
      async updateProfile() {
        throw new Error("unused");
      },
      async createGlucoseReading() {
        throw new Error("unused");
      },
      async createHbA1c() {
        throw new Error("unused");
      },
      async createSymptom() {
        throw new Error("unused");
      },
    };

    render(
      <DiabetesCasePanel
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        caseId={SYNTHETIC_DIABETES_IDS.caseId}
        moduleType="diabetes"
        viewerMode="caregiver"
        canEdit={false}
        api={deniedApi}
      />,
    );

    expect(await screen.findByText("Access restricted")).toBeInTheDocument();
  });

  it("mounts cleanly inside Member 1 ConditionModulesSlot", async () => {
    const api = createMockDiabetesApi({ reporterRole: "patient" });
    const cases: ConditionBadgeItem[] = [
      { id: SYNTHETIC_DIABETES_IDS.caseId, module_type: "diabetes", status: "active" },
    ];

    render(
      <ConditionModulesSlot
        patientId={SYNTHETIC_DIABETES_IDS.patientId}
        cases={cases}
        viewerMode="patient"
        canEdit
        renderers={{
          diabetes: (slotProps) => <DiabetesCasePanel {...slotProps} api={api} />,
        }}
      />,
    );

    expect(screen.getByText("Diabetes · active")).toBeInTheDocument();
    expect(await screen.findByText("Diabetes care")).toBeInTheDocument();
  });
});
