import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import {
  buildSyntheticAppointments,
  buildSyntheticCareTasks,
  createMockCareApi,
  dueLabel,
  PatientCareTasks,
  SYNTHETIC_PATIENT_IDS,
  UpcomingCare,
  type CareApi,
} from "@/features/patient-dashboard";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");

function mockApi() {
  return createMockCareApi({ now: () => NOW });
}

async function renderPage(api: CareApi = mockApi()) {
  render(<PatientCareTasks patientId={PATIENT_ID} api={api} now={NOW} />);
  return screen.findByRole("list", { name: "Open care tasks" });
}

function openTask(name: string) {
  return within(screen.getByRole("list", { name: "Open care tasks" })).getByRole("article", { name });
}

describe("<PatientCareTasks /> — tasks", () => {
  it("lists open tasks with unconfirmed ones first, then by due date", async () => {
    const list = await renderPage();
    const titles = within(list)
      .getAllByRole("article")
      .map((a) => within(a).getByRole("heading").textContent);
    expect(titles).toEqual([
      "Blood count before the next treatment session",
      "Bring your medication list to the next visit",
      "HbA1c blood test",
      "Eye examination reminder",
    ]);
    expect(within(openTask("HbA1c blood test")).getByText("Due in 5 days")).toBeInTheDocument();
    expect(within(openTask("HbA1c blood test")).getByText("Diabetes follow-up")).toBeInTheDocument();
  });

  it("describes a past-due task as unknown, never as missed or overdue", async () => {
    await renderPage();
    const task = openTask("Blood count before the next treatment session");
    expect(within(task).getByText("Not confirmed yet")).toBeInTheDocument();
    expect(within(task).getByText(/we don.t know yet whether this happened/)).toBeInTheDocument();
    expect(screen.getByText("1 task needs confirming")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/missed|overdue|non-?compliant|failed to/i);
  });

  it("marks a task as done after confirmation, with an optional note", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "updateCareTask");
    await renderPage(api);

    fireEvent.click(within(openTask("HbA1c blood test")).getByRole("button", { name: "Mark as done" }));
    const confirm = screen.getByRole("group", { name: "Confirm this task is done" });
    fireEvent.change(within(confirm).getByLabelText("Note for your care team (optional)"), {
      target: { value: "Done at the lab on Monday" },
    });
    fireEvent.click(within(confirm).getByRole("button", { name: "Yes, it's done" }));

    const finished = await screen.findByRole("list", { name: "Finished care tasks" });
    const done = await within(finished).findByRole("article", { name: "HbA1c blood test" });
    expect(within(done).getByText("Done")).toBeInTheDocument();
    expect(within(done).queryByRole("button")).not.toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(expect.any(String), {
      status: "completed",
      status_note: "Done at the lab on Monday",
    });
  });

  it("cancelling the confirmation changes nothing", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "updateCareTask");
    await renderPage(api);
    fireEvent.click(within(openTask("Eye examination reminder")).getByRole("button", { name: "Mark as done" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("group", { name: "Confirm this task is done" })).not.toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();
  });

  it("reports that a task has started", async () => {
    const api = mockApi();
    const spy = vi.spyOn(api, "updateCareTask");
    await renderPage(api);
    fireEvent.click(within(openTask("Eye examination reminder")).getByRole("button", { name: "I've started" }));
    expect(await within(openTask("Eye examination reminder")).findByText("In progress")).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith(expect.any(String), { status: "in_progress" });
    expect(within(openTask("Eye examination reminder")).queryByRole("button", { name: "I've started" })).not.toBeInTheDocument();
  });

  it("shows the server's refusal and keeps the task open", async () => {
    const api = mockApi();
    vi.spyOn(api, "updateCareTask").mockRejectedValue(
      new WaselCareApiError(403, "ACCESS_DENIED_SCOPE", "Not allowed", {}, "req_c1"),
    );
    await renderPage(api);
    fireEvent.click(within(openTask("HbA1c blood test")).getByRole("button", { name: "Mark as done" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, it's done" }));
    expect(await within(openTask("HbA1c blood test")).findByText(/Access restricted/)).toBeInTheDocument();
    expect(within(openTask("HbA1c blood test")).getByText("To do")).toBeInTheDocument();
  });

  it("keeps finished and cancelled tasks read-only in their own list", async () => {
    await renderPage();
    const finished = screen.getByRole("list", { name: "Finished care tasks" });
    expect(within(finished).getAllByRole("article")).toHaveLength(2);
    expect(within(finished).getByText("Cancelled")).toBeInTheDocument();
    expect(within(finished).queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("<PatientCareTasks /> — appointments and states", () => {
  it("lists only upcoming appointments, soonest first", async () => {
    await renderPage();
    const list = await screen.findByRole("list", { name: "Upcoming appointments" });
    const items = within(list).getAllByRole("article");
    expect(items.map((a) => within(a).getByRole("heading").textContent)).toEqual([
      "Treatment follow-up",
      "Diabetes review",
    ]);
    expect(within(items[0]).getByText("Synthetic Oncology Clinic, Tunis")).toBeInTheDocument();
    expect(within(items[0]).getByText("In 2 days ·")).toBeInTheDocument();
    expect(within(items[1]).getByText("Video call")).toBeInTheDocument();
    expect(screen.queryByText("General check-up")).not.toBeInTheDocument();
  });

  it("still shows appointments when tasks fail to load, and retries", async () => {
    const api = mockApi();
    vi.spyOn(api, "listCareTasks")
      .mockRejectedValueOnce(new WaselCareApiError(500, "HTTP_ERROR", "Boom", {}, "req_c2"))
      .mockResolvedValueOnce(buildSyntheticCareTasks(NOW));
    render(<PatientCareTasks patientId={PATIENT_ID} api={api} now={NOW} />);
    expect(await screen.findByText(/Reference: req_c2/)).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Upcoming appointments" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "Open care tasks" })).toBeInTheDocument();
  });

  it("shows empty states and labels mock data", async () => {
    render(
      <PatientCareTasks
        patientId={PATIENT_ID}
        api={createMockCareApi({ tasks: [], appointments: [], now: () => NOW })}
        now={NOW}
      />,
    );
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(/Loading/);
    expect(await screen.findByText("You have no care tasks.")).toBeInTheDocument();
    expect(await screen.findByText("No upcoming appointments.")).toBeInTheDocument();
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });
});

describe("<UpcomingCare />", () => {
  it("shows the next appointment and the first three open tasks, read-only", async () => {
    render(<UpcomingCare patientId={PATIENT_ID} api={mockApi()} now={NOW} />);
    const list = await screen.findByRole("list", { name: "Next care tasks" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(4); // 3 tasks + "and 1 more"
    expect(within(list).getByText("and 1 more")).toBeInTheDocument();
    expect(await screen.findByText("Treatment follow-up")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark as done" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /All tasks/ })).toHaveAttribute("href", "/patient/care-tasks");
  });
});

describe("dueLabel", () => {
  it("uses calm wording in Tunisia time", () => {
    const at = (iso: string) => dueLabel({ due_at: iso }, NOW);
    expect(at("2026-12-01T20:00:00Z")).toBe("Due today");
    expect(at("2026-12-01T23:30:00Z")).toBe("Due tomorrow"); // already 2 Dec in Tunis
    expect(at("2026-12-06T08:00:00Z")).toBe("Due in 5 days");
    expect(at("2026-12-30T08:00:00Z")).toBe("Due 30 Dec");
    expect(at("2026-11-28T08:00:00Z")).toBe("Was due 28 Nov");
    expect(dueLabel({ due_at: null }, NOW)).toBeNull();
  });
});

describe("createMockCareApi", () => {
  it("follows Member 4's rules: patients cannot reopen finished tasks or touch other patients", async () => {
    const api = createMockCareApi({ now: () => NOW, appointments: buildSyntheticAppointments(NOW) });
    const tasks = await api.listCareTasks(PATIENT_ID);
    const finished = tasks.find((t) => t.status === "completed");
    await expect(api.updateCareTask(finished!.id, { status: "in_progress" })).rejects.toMatchObject({
      status: 400,
      code: "INVALID_STATE_TRANSITION",
    });
    await expect(api.listCareTasks("00000000-0000-4000-8000-000000000000")).rejects.toMatchObject({ status: 403 });
  });
});
