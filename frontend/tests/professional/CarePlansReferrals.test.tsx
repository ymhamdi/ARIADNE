import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CarePlanPanel, ReferralPanel, createMockCoordinationApi } from "@/features/care-coordination";
import { DoctorPatientWorkspace, SYNTHETIC_DOCTOR_IDS, createMockDoctorWorkspaceApi } from "@/features/doctor-workspace";

const NOW = new Date("2026-12-02T09:00:00Z");
const PATIENT = SYNTHETIC_DOCTOR_IDS.patientA;

function coordination(viewer: "clinician" | "patient" = "clinician") {
  return createMockCoordinationApi({ viewer, tasks: [], now: () => NOW });
}

describe("<CarePlanPanel />", () => {
  it("is read-only for non-authors", async () => {
    const api = coordination("clinician");
    await api.createCarePlan(PATIENT, { title: "Synthetic plan", goal_summary: "Keep HbA1c checks on time" });
    render(<CarePlanPanel patientId={PATIENT} api={api} canCreate={false} />);
    expect(await screen.findByText("Synthetic plan")).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "New care plan" })).not.toBeInTheDocument();
  });

  it("validates, creates a plan linked to a condition and reports the new list", async () => {
    const api = coordination();
    const spy = vi.spyOn(api, "createCarePlan");
    const onChanged = vi.fn();
    render(
      <CarePlanPanel
        patientId={PATIENT}
        api={api}
        canCreate
        conditionCases={[{ id: SYNTHETIC_DOCTOR_IDS.diabetesCaseId, label: "Diabetes record" }]}
        onChanged={onChanged}
        now={() => NOW}
      />,
    );
    const form = await screen.findByRole("form", { name: "New care plan" });
    fireEvent.change(within(form).getByLabelText("Review date (optional)"), { target: { value: "2026-11-01" } });
    fireEvent.click(within(form).getByRole("button", { name: "Create care plan" }));
    expect(await within(form).findByText(/Give the plan a title\..*review date cannot be in the past/)).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();

    fireEvent.change(within(form).getByLabelText("Plan title"), { target: { value: "Diabetes follow-up 2027" } });
    fireEvent.change(within(form).getByLabelText("Goal"), { target: { value: "Quarterly checks and eye exam" } });
    fireEvent.change(within(form).getByLabelText("Review date (optional)"), { target: { value: "2027-03-01" } });
    fireEvent.change(within(form).getByLabelText("Linked condition (optional)"), {
      target: { value: SYNTHETIC_DOCTOR_IDS.diabetesCaseId },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Create care plan" }));

    expect(await screen.findByText('Care plan "Diabetes follow-up 2027" created.')).toBeInTheDocument();
    const list = await screen.findByRole("list", { name: "Care plans" });
    expect(within(list).getByText("Active")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(PATIENT, {
      title: "Diabetes follow-up 2027",
      goal_summary: "Quarterly checks and eye exam",
      review_date: "2027-03-01",
      condition_case_id: SYNTHETIC_DOCTOR_IDS.diabetesCaseId,
    });
    await waitFor(() => expect(onChanged).toHaveBeenLastCalledWith([expect.objectContaining({ title: "Diabetes follow-up 2027" })]));
  });
});

describe("<ReferralPanel />", () => {
  it("sends a referral with a tracked follow-up visit", async () => {
    const api = coordination();
    const spy = vi.spyOn(api, "createReferral");
    const onTaskCreated = vi.fn();
    render(<ReferralPanel patientId={PATIENT} api={api} canCreate onTaskCreated={onTaskCreated} now={() => NOW} />);

    const form = await screen.findByRole("form", { name: "New referral" });
    fireEvent.change(within(form).getByLabelText("Specialty"), { target: { value: "Endocrinology" } });
    fireEvent.change(within(form).getByLabelText("Reason for referral"), {
      target: { value: "Synthetic: review of glucose follow-up" },
    });
    fireEvent.change(within(form).getByLabelText("Track the specialist visit by (optional)"), {
      target: { value: "2026-12-30T09:00" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Send referral" }));

    expect(await screen.findByText("Referral to Endocrinology sent, with a follow-up task.")).toBeInTheDocument();
    expect(onTaskCreated).toHaveBeenCalledTimes(1);
    const list = await screen.findByRole("list", { name: "Referrals" });
    expect(within(list).getByText("Follow-up visit tracked as a care task")).toBeInTheDocument();
    expect(spy.mock.calls[0][1]).toEqual({
      target_specialty: "Endocrinology",
      reason: "Synthetic: review of glucose follow-up",
      follow_up_due_at: expect.stringMatching(/^2026-12-30T\d{2}:00:00\.000Z$/),
    });
    const tasks = await api.listTasks(PATIENT);
    expect(tasks.map((t) => t.task_type)).toEqual(["referral_follow_up"]);
  });

  it("refuses a follow-up date in the past before calling the API", async () => {
    const api = coordination();
    const spy = vi.spyOn(api, "createReferral");
    render(<ReferralPanel patientId={PATIENT} api={api} canCreate now={() => NOW} />);
    const form = await screen.findByRole("form", { name: "New referral" });
    fireEvent.change(within(form).getByLabelText("Specialty"), { target: { value: "Cardiology" } });
    fireEvent.change(within(form).getByLabelText("Reason for referral"), { target: { value: "Synthetic" } });
    fireEvent.change(within(form).getByLabelText("Track the specialist visit by (optional)"), {
      target: { value: "2026-11-30T09:00" },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Send referral" }));
    expect(await within(form).findByText("The follow-up date must be in the future.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("<DoctorPatientWorkspace /> plans & referrals tab", () => {
  it("makes a new plan selectable in the care-task form", async () => {
    const coordinationApi = coordination();
    render(
      <DoctorPatientWorkspace
        patientId={PATIENT}
        api={createMockDoctorWorkspaceApi({ now: () => NOW })}
        coordinationApi={coordinationApi}
        initialTab="plans"
      />,
    );
    const form = await screen.findByRole("form", { name: "New care plan" });
    fireEvent.change(within(form).getByLabelText("Plan title"), { target: { value: "Post-discharge plan" } });
    fireEvent.change(within(form).getByLabelText("Goal"), { target: { value: "Follow-up within 4 weeks" } });
    expect(within(form).getByRole("option", { name: "Diabetes record" })).toBeInTheDocument();
    fireEvent.click(within(form).getByRole("button", { name: "Create care plan" }));
    await screen.findByText('Care plan "Post-discharge plan" created.');

    fireEvent.click(screen.getByRole("button", { name: "Care tasks" }));
    const planSelect = await screen.findByLabelText("Care plan (optional)");
    expect(within(planSelect).getByRole("option", { name: "Post-discharge plan" })).toBeInTheDocument();
  });

  it("does not offer plans or referrals when care tasks are out of scope", async () => {
    render(
      <DoctorPatientWorkspace
        patientId={SYNTHETIC_DOCTOR_IDS.patientB}
        api={createMockDoctorWorkspaceApi({ now: () => NOW })}
        coordinationApi={coordination()}
        initialTab="plans"
      />,
    );
    expect(await screen.findByText("Care tasks are not shared with you")).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "New referral" })).not.toBeInTheDocument();
  });
});
