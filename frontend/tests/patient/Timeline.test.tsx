import React from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { PaginatedResponse } from "@/lib/types/contracts";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticTimeline,
  createMockTimelineApi,
  MAX_PAGES_PER_LOAD,
  PatientTimeline,
  type TimelineApi,
  type TimelineEventDTO,
} from "@/features/timeline";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");
const EVENTS = buildSyntheticTimeline(NOW);
const CANCER = EVENTS.filter((e) => e.data_category === "cancer");
const DIABETES = EVENTS.filter((e) => e.data_category === "diabetes");
const CORE = EVENTS.filter((e) => e.data_category !== "cancer" && e.data_category !== "diabetes");

function spiedMockApi(events: TimelineEventDTO[] = EVENTS) {
  const api = createMockTimelineApi({ events, now: () => NOW });
  const spy = vi.spyOn(api, "listEvents");
  return { api, spy };
}

function shownTitles(): string[] {
  return screen.getAllByRole("article").map((a) => within(a).getByRole("heading").textContent ?? "");
}

async function renderTimeline(api: TimelineApi, pageSize = 100) {
  render(<PatientTimeline patientId={PATIENT_ID} api={api} pageSize={pageSize} />);
  await screen.findAllByRole("article");
}

function clickFilter(label: string) {
  const group = screen.getByRole("group", { name: "Filter timeline" });
  fireEvent.click(within(group).getByRole("button", { name: label }));
}

function event(overrides: Partial<TimelineEventDTO>): TimelineEventDTO {
  return { ...EVENTS[0], ...overrides };
}

describe("<PatientTimeline /> — ordering and filters", () => {
  it("shows events newest first even if a page arrives unsorted", async () => {
    const shuffled = [EVENTS[5], EVENTS[0], EVENTS[9], EVENTS[2]];
    const api: TimelineApi = {
      isMock: false,
      listEvents: async () => ({ items: shuffled, total: 4, limit: 100, offset: 0, has_more: false }),
    };
    await renderTimeline(api);
    expect(shownTitles()).toEqual([EVENTS[0], EVENTS[2], EVENTS[5], EVENTS[9]].map((e) => e.title));
  });

  it("All shows every available event without a category filter", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api);
    expect(screen.getAllByRole("article")).toHaveLength(EVENTS.length);
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: undefined, limit: 100, offset: 0 });
    expect(screen.getByRole("button", { name: "All" })).toHaveAttribute("aria-pressed", "true");
  });

  it("Core excludes Cancer and Diabetes events (filtered on the client)", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api);
    clickFilter("Core");
    await screen.findByText(`Showing ${CORE.length} events`);

    expect(screen.getAllByRole("article")).toHaveLength(CORE.length);
    expect(screen.queryByText("Cancer follow-up")).not.toBeInTheDocument();
    expect(screen.queryByText("Diabetes follow-up")).not.toBeInTheDocument();
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: undefined, limit: 100, offset: 0 });
  });

  it("Cancer shows only Cancer events using the server category filter", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api);
    clickFilter("Cancer");
    await screen.findByText(`Showing ${CANCER.length} of ${CANCER.length} events`);

    expect(shownTitles()).toEqual(CANCER.map((e) => e.title));
    expect(screen.getAllByText("Cancer follow-up")).toHaveLength(CANCER.length);
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: "cancer", limit: 100, offset: 0 });
  });

  it("Diabetes shows only Diabetes events using the server category filter", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api);
    clickFilter("Diabetes");
    await screen.findByText(`Showing ${DIABETES.length} of ${DIABETES.length} events`);

    expect(shownTitles()).toEqual(DIABETES.map((e) => e.title));
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: "diabetes", limit: 100, offset: 0 });
  });

  it("marks a care task linked to a condition without calling it a condition event", async () => {
    const { api } = spiedMockApi();
    await renderTimeline(api);
    const task = screen.getByRole("article", { name: "Eye examination reminder" });
    expect(within(task).getByText("Care tasks")).toBeInTheDocument();
    expect(within(task).getByText("Linked to a condition follow-up")).toBeInTheDocument();
  });
});

describe("<PatientTimeline /> — pagination", () => {
  it("loads the next page at the right offset and appends it", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api, 5);

    expect(shownTitles()).toEqual(EVENTS.slice(0, 5).map((e) => e.title));
    expect(screen.getByText(`Showing 5 of ${EVENTS.length} events`)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Show older events" }));
    await screen.findByText(`Showing 10 of ${EVENTS.length} events`);

    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: undefined, limit: 5, offset: 5 });
    expect(shownTitles()).toEqual(EVENTS.slice(0, 10).map((e) => e.title));
  });

  it("hides the load button once every event is shown", async () => {
    const { api } = spiedMockApi();
    await renderTimeline(api, 20);
    fireEvent.click(screen.getByRole("button", { name: "Show older events" }));
    await screen.findByText(`Showing ${EVENTS.length} of ${EVENTS.length} events`);
    expect(screen.queryByRole("button", { name: "Show older events" })).not.toBeInTheDocument();
  });

  it("resets to the first page when the filter changes", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api, 5);
    fireEvent.click(screen.getByRole("button", { name: "Show older events" }));
    await screen.findByText(`Showing 10 of ${EVENTS.length} events`);

    clickFilter("Cancer");
    await screen.findByText(`Showing ${CANCER.length} of ${CANCER.length} events`);
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: "cancer", limit: 5, offset: 0 });

    clickFilter("All");
    await screen.findByText(`Showing 5 of ${EVENTS.length} events`);
    expect(spy).toHaveBeenLastCalledWith(PATIENT_ID, { category: undefined, limit: 5, offset: 0 });
    expect(screen.getAllByRole("article")).toHaveLength(5);
  });

  it("Core keeps reading server pages until a page of Core events is collected", async () => {
    const { api, spy } = spiedMockApi();
    await renderTimeline(api, 5);
    spy.mockClear();
    clickFilter("Core");

    // Server page 1 (offset 0) holds 3 Core events, page 2 (offset 5) adds 4 more.
    await screen.findByText("Showing 7 events");
    expect(spy.mock.calls.map(([, q]) => q?.offset)).toEqual([0, 5]);
    expect(shownTitles()).toEqual(CORE.slice(0, 7).map((e) => e.title));
  });

  it("caps the Core scan and says so honestly when nothing matched yet", async () => {
    const cancerOnly = Array.from({ length: 40 }, (_, i) =>
      event({
        id: `00000000-0000-4000-c000-${i.toString(16).padStart(12, "0")}`,
        event_time: new Date(NOW.getTime() - (i + 1) * 3600_000).toISOString(),
        data_category: "cancer",
      }),
    );
    const { api, spy } = spiedMockApi(cancerOnly);
    render(<PatientTimeline patientId={PATIENT_ID} api={api} pageSize={2} initialFilter="core" />);

    expect(
      await screen.findByText("No Core events among the most recent events checked so far."),
    ).toBeInTheDocument();
    expect(spy).toHaveBeenCalledTimes(MAX_PAGES_PER_LOAD);
    expect(screen.getByRole("button", { name: "Show older events" })).toBeInTheDocument();
  });

  it("ignores a slow response from a filter the user already left", async () => {
    let resolveAll: (page: PaginatedResponse<TimelineEventDTO>) => void = () => {};
    const mock = createMockTimelineApi({ events: EVENTS });
    const api: TimelineApi = {
      isMock: false,
      listEvents: (id, query) =>
        query?.category
          ? mock.listEvents(id, query)
          : new Promise((resolve) => {
              resolveAll = resolve;
            }),
    };
    render(<PatientTimeline patientId={PATIENT_ID} api={api} />);
    clickFilter("Cancer");
    await screen.findByText(`Showing ${CANCER.length} of ${CANCER.length} events`);

    await act(async () => {
      resolveAll({ items: EVENTS, total: EVENTS.length, limit: 20, offset: 0, has_more: true });
    });
    expect(screen.getAllByRole("article")).toHaveLength(CANCER.length);
  });
});

describe("<PatientTimeline /> — provenance", () => {
  it("gives clinician-verified and AI-extracted events distinct badges", async () => {
    const verified = event({ id: "00000000-0000-4000-d000-000000000001", title: "Signed note", verification_status: "clinician_verified" });
    const extracted = event({
      id: "00000000-0000-4000-d000-000000000002",
      title: "Extracted lab value",
      event_time: new Date(NOW.getTime() - 7200_000).toISOString(),
      verification_status: "ai_extracted",
    });
    await renderTimeline(createMockTimelineApi({ events: [verified, extracted] }));

    const v = screen.getByRole("article", { name: "Signed note" });
    const x = screen.getByRole("article", { name: "Extracted lab value" });
    expect(within(v).getByText("Clinician Verified")).toBeInTheDocument();
    expect(within(v).queryByText("AI Extracted — Review Needed")).not.toBeInTheDocument();
    expect(within(x).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
    expect(within(x).queryByText("Clinician Verified")).not.toBeInTheDocument();
  });

  it("shows a rejected AI output as rejected", async () => {
    await renderTimeline(spiedMockApi().api);
    const rejected = screen.getByRole("article", { name: "AI consultation prep rejected" });
    expect(within(rejected).getByText("Rejected")).toBeInTheDocument();
    expect(within(rejected).getByText("Source: AI assistant (reviewed by a person)")).toBeInTheDocument();
  });

  it("explains every label, including AI drafts, with the shared badges", async () => {
    await renderTimeline(spiedMockApi().api);
    const legend = screen.getByText("What do the labels mean?").closest("details") as HTMLElement;
    expect(within(legend).getByText("AI Draft — Requires Review")).toBeInTheDocument();
    expect(within(legend).getByText("Patient Confirmed")).toBeInTheDocument();
    expect(within(legend).getByText("Self-Reported")).toBeInTheDocument();
  });
});

describe("<PatientTimeline /> — states", () => {
  it("shows a loading state before the first page arrives", () => {
    const api: TimelineApi = { isMock: false, listEvents: () => new Promise(() => {}) };
    render(<PatientTimeline patientId={PATIENT_ID} api={api} />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading your timeline");
  });

  it("shows an empty state when there are no events", async () => {
    render(<PatientTimeline patientId={PATIENT_ID} api={createMockTimelineApi({ events: [] })} />);
    expect(await screen.findByText("Your timeline has no events yet.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show older events" })).not.toBeInTheDocument();
  });

  it("shows an error with a working retry", async () => {
    const mock = createMockTimelineApi({ events: EVENTS });
    const listEvents = vi
      .fn<TimelineApi["listEvents"]>()
      .mockRejectedValueOnce(new WaselCareApiError(500, "HTTP_ERROR", "Boom", {}, "req_7"))
      .mockImplementation((id, q) => mock.listEvents(id, q));
    render(<PatientTimeline patientId={PATIENT_ID} api={{ isMock: false, listEvents }} />);

    expect(await screen.findByText(/Reference: req_7/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findAllByRole("article")).not.toHaveLength(0);
  });

  it("labels synthetic data when the MOCK_ADAPTER is used", async () => {
    await renderTimeline(spiedMockApi().api);
    expect(screen.getByText("Synthetic demo data")).toBeInTheDocument();
  });

  it("does not show the mock label for a live adapter", async () => {
    const mock = createMockTimelineApi({ events: EVENTS });
    await renderTimeline({ isMock: false, listEvents: (id, q) => mock.listEvents(id, q) });
    expect(screen.queryByText("Synthetic demo data")).not.toBeInTheDocument();
  });
});
