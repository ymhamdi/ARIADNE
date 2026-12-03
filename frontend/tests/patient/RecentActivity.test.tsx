import React from "react";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WaselCareApiError } from "@/lib/api-client/client";
import { SYNTHETIC_PATIENT_IDS } from "@/features/patient-dashboard";
import {
  buildSyntheticTimeline,
  createMockTimelineApi,
  dayParts,
  RecentActivity,
  type TimelineApi,
} from "@/features/timeline";

const PATIENT_ID = SYNTHETIC_PATIENT_IDS.patientId;
const NOW = new Date("2026-12-01T10:00:00Z");
const EVENTS = buildSyntheticTimeline(NOW);

describe("<RecentActivity />", () => {
  it("shows only the newest events, asks for no more than it shows, and links to the timeline", async () => {
    const api = createMockTimelineApi({ events: EVENTS, now: () => NOW });
    const spy = vi.spyOn(api, "listEvents");
    render(<RecentActivity patientId={PATIENT_ID} api={api} limit={3} />);

    const list = await screen.findByRole("list", { name: "Recent activity" });
    const titles = within(list)
      .getAllByRole("listitem")
      .map((li) => li.querySelector("p")?.textContent);
    expect(titles).toEqual(EVENTS.slice(0, 3).map((e) => e.title));
    expect(spy.mock.calls[0][1]).toMatchObject({ limit: 3 });
    expect(screen.getByRole("link", { name: /Full timeline/ })).toHaveAttribute("href", "/patient/timeline");
  });

  it("keeps an AI-extracted event visibly different from a clinician-verified one", async () => {
    const verified = { ...EVENTS[0], id: "v", title: "Signed note", verification_status: "clinician_verified" as const };
    const extracted = { ...EVENTS[1], id: "x", title: "Extracted value", verification_status: "ai_extracted" as const };
    const api: TimelineApi = {
      isMock: false,
      listEvents: async () => ({ items: [verified, extracted], total: 2, limit: 4, offset: 0, has_more: false }),
    };
    render(<RecentActivity patientId={PATIENT_ID} api={api} />);
    const list = await screen.findByRole("list", { name: "Recent activity" });
    const [first, second] = within(list).getAllByRole("listitem");
    expect(within(first).getByText("Clinician Verified")).toBeInTheDocument();
    expect(within(second).getByText("AI Extracted — Review Needed")).toBeInTheDocument();
  });

  it("shows a calm message and a retry when loading fails", async () => {
    const api: TimelineApi = {
      isMock: false,
      listEvents: async () => {
        throw new WaselCareApiError(500, "INTERNAL_ERROR", "boom", {}, "req_1");
      },
    };
    render(<RecentActivity patientId={PATIENT_ID} api={api} />);
    expect(await screen.findByText(/Recent activity could not be loaded/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("shows an empty state when nothing is recorded", async () => {
    const api = createMockTimelineApi({ events: [], now: () => NOW });
    render(<RecentActivity patientId={PATIENT_ID} api={api} />);
    expect(await screen.findByText("Nothing recorded yet")).toBeInTheDocument();
  });
});

describe("dayParts", () => {
  it("labels today and yesterday in Tunisia time, otherwise the weekday", () => {
    expect(dayParts("2026-12-01T08:00:00Z", NOW)).toEqual({ label: "Today", day: "1", monthYear: "Dec 2026" });
    expect(dayParts("2026-11-30T08:00:00Z", NOW)?.label).toBe("Yesterday");
    expect(dayParts("2026-11-26T08:00:00Z", NOW)?.label).toBe("Thu");
    // 23:30 UTC on 30 Nov is already 1 Dec in Tunis (UTC+1).
    expect(dayParts("2026-11-30T23:30:00Z", NOW)?.label).toBe("Today");
    expect(dayParts("not a date", NOW)).toBeNull();
  });
});
