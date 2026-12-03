import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CareTaskBoard, CareTaskForm } from "@/features/care-coordination";
import type { CoordinationApi } from "@/features/care-coordination/api";
import { buildSyntheticTasks, createMockCoordinationApi } from "@/features/care-coordination/mocks";
import { WaselCareApiError } from "@/lib/api-client/client";

const PATIENT_ID = "00000000-0000-4000-8000-0000000000a1";
const NOW = new Date("2026-12-02T09:00:00Z");

function api(viewer: "clinician" | "patient" | "caregiver"): CoordinationApi {
  return createMockCoordinationApi({ viewer, tasks: buildSyntheticTasks(NOW), now: () => NOW });
}

describe("<CareTaskBoard />", () => {
  it("shows overdue items as 'status unknown' with non-judgemental wording", async () => {
    render(<CareTaskBoard patientId={PATIENT_ID} viewer="patient" api={api("patient")} />);

    const unknown = await screen.findByRole("list", { name: "Tasks needing confirmation" });
    expect(within(unknown).getByText("Synthetic blood test before next visit (demo)")).toBeInTheDocument();
    expect(within(unknown).getByText("Status unknown")).toBeInTheDocument();
    expect(screen.getByText(/does not mean the step was missed/)).toBeInTheDocument();
    expect(screen.queryByText(/non.?compli/i)).not.toBeInTheDocument();
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });

  it("lets a patient confirm a task but never offers cancel or reschedule", async () => {
    const patientApi = api("patient");
    const spy = vi.spyOn(patientApi, "updateTask");
    render(<CareTaskBoard patientId={PATIENT_ID} viewer="patient" api={patientApi} />);

    const unknown = await screen.findByRole("list", { name: "Tasks needing confirmation" });
    expect(screen.queryByRole("button", { name: "Cancel task" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("New due date")).not.toBeInTheDocument();

    fireEvent.click(within(unknown).getByRole("button", { name: "Confirm it was done" }));
    expect(await screen.findByText("Confirmed as done.")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(expect.any(String), { status: "completed" });
    expect(screen.queryByRole("list", { name: "Tasks needing confirmation" })).not.toBeInTheDocument();
    expect(screen.getByText("Closed (2)")).toBeInTheDocument();
  });

  it("shows a caregiver without manage rights the tasks but no buttons", async () => {
    render(
      <CareTaskBoard patientId={PATIENT_ID} viewer="caregiver" canManage={false} api={api("caregiver")} />,
    );
    await screen.findByRole("list", { name: "Open tasks" });
    expect(screen.queryByRole("button", { name: /Mark done|Confirm it was done|Start/ })).not.toBeInTheDocument();
  });

  it("lets a clinician re-open an unknown task with a new due date", async () => {
    const doctorApi = api("clinician");
    const spy = vi.spyOn(doctorApi, "updateTask");
    render(<CareTaskBoard patientId={PATIENT_ID} viewer="clinician" api={doctorApi} />);

    const unknown = await screen.findByRole("list", { name: "Tasks needing confirmation" });
    fireEvent.change(within(unknown).getByLabelText("New due date"), {
      target: { value: "2026-12-20" },
    });
    fireEvent.click(within(unknown).getByRole("button", { name: "Re-open" }));

    expect(await screen.findByText("Task re-opened with a new date.")).toBeInTheDocument();
    const body = spy.mock.calls[0][1];
    expect(body).toEqual({ due_at: "2026-12-20T22:59:00.000Z" });
    const open = screen.getByRole("list", { name: "Open tasks" });
    expect(within(open).getByText("Synthetic blood test before next visit (demo)")).toBeInTheDocument();
  });

  it("surfaces a server refusal instead of pretending the update worked", async () => {
    const refusing = api("clinician");
    vi.spyOn(refusing, "updateTask").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Requested data category is outside scope."),
    );
    render(<CareTaskBoard patientId={PATIENT_ID} viewer="clinician" api={refusing} />);
    const open = await screen.findByRole("list", { name: "Open tasks" });
    fireEvent.click(within(open).getByRole("button", { name: "Mark done" }));
    expect(await screen.findByText(/Not allowed: Requested data category/)).toBeInTheDocument();
    expect(within(open).getByText("To do")).toBeInTheDocument();
  });

  it("shows an explicit error when the list is refused", async () => {
    const refusing = api("clinician");
    vi.spyOn(refusing, "listTasks").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_RELATIONSHIP", "No active care relationship."),
    );
    render(<CareTaskBoard patientId={PATIENT_ID} viewer="clinician" api={refusing} />);
    expect(await screen.findByText("Care tasks could not be loaded")).toBeInTheDocument();
    expect(screen.getByText(/No active care relationship/)).toBeInTheDocument();
  });
});

describe("<CareTaskForm />", () => {
  it("validates title and future due date before calling the API", async () => {
    const doctorApi = api("clinician");
    const spy = vi.spyOn(doctorApi, "createTask");
    render(<CareTaskForm patientId={PATIENT_ID} api={doctorApi} now={() => NOW} />);

    fireEvent.change(screen.getByLabelText("Due date (optional)"), {
      target: { value: "2026-11-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add care task" }));

    expect(await screen.findByText("Give the task a title (at least 2 characters).")).toBeInTheDocument();
    expect(screen.getByText("The due date must be in the future.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("asks for a date only, so a due date typed without a time is not lost", () => {
    render(<CareTaskForm patientId={PATIENT_ID} api={api("clinician")} now={() => NOW} />);
    expect(screen.getByLabelText("Due date (optional)")).toHaveAttribute("type", "date");
  });

  it("refuses a half-typed due date instead of saving the task without one", async () => {
    const doctorApi = api("clinician");
    const spy = vi.spyOn(doctorApi, "createTask");
    render(<CareTaskForm patientId={PATIENT_ID} api={doctorApi} now={() => NOW} />);
    fireEvent.change(screen.getByLabelText("Task"), { target: { value: "Synthetic HbA1c check" } });
    // The browser keeps "28/12/----" to itself: value is "" and validity.badInput is true.
    screen.getByLabelText<HTMLInputElement>("Due date (optional)").setCustomValidity("incomplete");
    fireEvent.click(screen.getByRole("button", { name: "Add care task" }));
    expect(await screen.findByText("The due date is not complete.")).toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("creates a task with an aware UTC due date and reports success", async () => {
    const doctorApi = api("clinician");
    const spy = vi.spyOn(doctorApi, "createTask");
    const onCreated = vi.fn();
    render(
      <CareTaskForm
        patientId={PATIENT_ID}
        api={doctorApi}
        assignToUserId={PATIENT_ID}
        onCreated={onCreated}
        now={() => NOW}
      />,
    );

    fireEvent.change(screen.getByLabelText("Task"), { target: { value: "Synthetic HbA1c check" } });
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "lab_test" } });
    fireEvent.change(screen.getByLabelText("Due date (optional)"), {
      target: { value: "2027-03-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add care task" }));

    expect(await screen.findByText('Task "Synthetic HbA1c check" added.')).toBeInTheDocument();
    await waitFor(() => expect(onCreated).toHaveBeenCalledTimes(1));
    expect(spy).toHaveBeenCalledWith(PATIENT_ID, {
      title: "Synthetic HbA1c check",
      task_type: "lab_test",
      due_at: "2027-03-01T22:59:00.000Z",
      description: null,
      care_plan_id: null,
      assigned_to_user_id: PATIENT_ID,
    });
  });
});
