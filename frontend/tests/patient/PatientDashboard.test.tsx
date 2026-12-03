import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import {
  PatientDashboard,
  PatientScope,
  buildSyntheticSummary,
  createMockPatientCoreApi,
  resolvePatientId,
  SYNTHETIC_PATIENT_IDS,
  type PatientCoreApi,
} from "@/features/patient-dashboard";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");

function mockApi(): PatientCoreApi {
  return createMockPatientCoreApi({ now: () => NOW });
}

async function renderReady(api: PatientCoreApi = mockApi()) {
  render(<PatientDashboard patientId={PATIENT_ID} api={api} />);
  await screen.findByText("Salma Testpatient (synthetic)");
}

describe("<PatientDashboard /> — summary rendering", () => {
  it("renders profile, allergies, conditions and measurements from the summary", async () => {
    await renderReady();

    expect(screen.getByText("Penicillin")).toBeInTheDocument();
    expect(screen.getByText("Type 2 diabetes")).toBeInTheDocument();
    expect(screen.getByText("HbA1c: 7.2 %")).toBeInTheDocument();
    expect(screen.getByText("14 Mar 1968")).toBeInTheDocument();
  });

  it("labels synthetic data when the MOCK_ADAPTER is used", async () => {
    await renderReady();
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });

  it("does not show the mock label for a live adapter", async () => {
    const live: PatientCoreApi = {
      isMock: false,
      getSummary: async () => buildSyntheticSummary(NOW),
    };
    await renderReady(live);
    expect(screen.queryByText("Synthetic demo data")).not.toBeInTheDocument();
  });
});

describe("<PatientDashboard /> — provenance and AI safety", () => {
  it("gives clinician-verified and AI-extracted items distinct badges", async () => {
    await renderReady();

    const recorded = screen.getByRole("list", { name: "Recorded allergies" });
    expect(within(recorded).getByText("Penicillin")).toBeInTheDocument();
    expect(within(recorded).getByText("Clinician Verified")).toBeInTheDocument();

    const review = screen.getByRole("region", { name: "allergies awaiting your review" });
    expect(within(review).getByText("Sulfonamides")).toBeInTheDocument();
    expect(within(review).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
  });

  it("never lists an unconfirmed AI extraction among recorded items", async () => {
    await renderReady();

    const recordedAllergies = screen.getByRole("list", { name: "Recorded allergies" });
    expect(within(recordedAllergies).queryByText("Sulfonamides")).not.toBeInTheDocument();
    expect(within(recordedAllergies).queryByText("AI Extracted — Review Needed")).not.toBeInTheDocument();

    const recordedConditions = screen.getByRole("list", { name: "Recorded conditions" });
    expect(within(recordedConditions).queryByText("Iron-deficiency anaemia")).not.toBeInTheDocument();
    const conditionReview = screen.getByRole("region", { name: "conditions awaiting your review" });
    expect(within(conditionReview).getByText("Iron-deficiency anaemia")).toBeInTheDocument();
  });

  it("shows the document source of an extracted item", async () => {
    await renderReady();
    const review = screen.getByRole("region", { name: "allergies awaiting your review" });
    expect(within(review).getByText("Read from a document · page 2")).toBeInTheDocument();
    expect(within(review).getByText("“Allergy: sulfonamides (rash)”")).toBeInTheDocument();
  });

  it("leaves rejected items out of the record entirely", async () => {
    const summary = buildSyntheticSummary(NOW);
    summary.allergies[1].provenance.verification_status = "rejected";
    await renderReady(createMockPatientCoreApi({ summary }));

    expect(screen.queryByText("Sulfonamides")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("region", { name: "allergies awaiting your review" }),
    ).not.toBeInTheDocument();
  });

  it("says nothing is confirmed when only AI extractions exist", async () => {
    const summary = buildSyntheticSummary(NOW);
    summary.allergies = [summary.allergies[1]];
    await renderReady(createMockPatientCoreApi({ summary }));
    expect(screen.getByText("No confirmed allergies yet.")).toBeInTheDocument();
  });

  it("says the severity is not recorded instead of naming one", async () => {
    const summary = buildSyntheticSummary(NOW);
    summary.allergies = [{ ...summary.allergies[0], severity: "unknown" }];
    await renderReady(createMockPatientCoreApi({ summary }));
    expect(screen.getByText("Severity not recorded")).toBeInTheDocument();
    expect(screen.queryByText("unknown")).not.toBeInTheDocument();
  });
});

describe("<PatientDashboard /> — errors", () => {
  it("shows an access-restricted message on 403 and can retry", async () => {
    const getSummary = vi
      .fn<PatientCoreApi["getSummary"]>()
      .mockRejectedValueOnce(
        new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "No relationship."),
      )
      .mockResolvedValueOnce(buildSyntheticSummary(NOW));
    render(<PatientDashboard patientId={PATIENT_ID} api={{ isMock: false, getSummary }} />);

    expect(await screen.findByText("Access restricted")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Penicillin")).toBeInTheDocument();
    expect(getSummary).toHaveBeenCalledTimes(2);
  });

  it("shows the request reference for unexpected server errors", async () => {
    const getSummary = vi
      .fn<PatientCoreApi["getSummary"]>()
      .mockRejectedValue(new WaselCareApiError(500, "HTTP_ERROR", "Boom", {}, "req_42"));
    render(<PatientDashboard patientId={PATIENT_ID} api={{ isMock: false, getSummary }} />);

    expect(await screen.findByText("Something went wrong")).toBeInTheDocument();
    expect(screen.getByText(/Reference: req_42/)).toBeInTheDocument();
  });

  it("asks the user to sign in again when the token is invalid", async () => {
    const getSummary = vi
      .fn<PatientCoreApi["getSummary"]>()
      .mockRejectedValue(new WaselCareApiError(401, "AUTH_TOKEN_INVALID", "Expired"));
    render(<PatientDashboard patientId={PATIENT_ID} api={{ isMock: false, getSummary }} />);
    expect(await screen.findByText("Session expired")).toBeInTheDocument();
  });
});

describe("<PatientScope /> — patient ID resolution (D1)", () => {
  it("resolves the synthetic patient only in mock mode", () => {
    expect(resolvePatientId(true)).toEqual({
      status: "resolved",
      patientId: PATIENT_ID,
      source: "mock",
    });
    expect(resolvePatientId(false)).toEqual({
      status: "unresolved",
      reason: "integration_pending",
    });
  });

  it("shows the pending-integration notice and requests no data when unresolved", () => {
    const renderChild = vi.fn(() => <p>child</p>);
    render(<PatientScope resolution={resolvePatientId(false)}>{renderChild}</PatientScope>);

    expect(screen.getByText("Patient record not linked yet")).toBeInTheDocument();
    expect(renderChild).not.toHaveBeenCalled();
  });

  it("renders its children with the resolved patient ID", () => {
    render(
      <PatientScope resolution={resolvePatientId(true)}>
        {(patientId) => <p>Patient {patientId}</p>}
      </PatientScope>,
    );
    expect(screen.getByText(`Patient ${PATIENT_ID}`)).toBeInTheDocument();
  });

  it("lets a signed-in patient create their profile when missing_profile is returned", async () => {
    const onCreateProfile = vi.fn().mockResolvedValue(undefined);
    const onClaimProfile = vi.fn().mockResolvedValue(undefined);
    render(
      <PatientScope
        resolution={{
          status: "missing_profile",
          defaultFirstName: "Samira",
          defaultLastName: "Mansour",
          onCreateProfile,
          onClaimProfile,
        }}
      >
        {(patientId) => <p>Patient {patientId}</p>}
      </PatientScope>,
    );

    expect(screen.getByText("Set up your patient record")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create my patient record" }));
    expect(onCreateProfile).toHaveBeenCalledWith("Samira", "Mansour");
  });
});
