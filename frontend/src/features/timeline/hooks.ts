"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { USE_MOCKS } from "@/features/patient-dashboard";
import { createLiveTimelineApi, type TimelineApi } from "@/features/timeline/api";
import { matchesFilter, serverCategory } from "@/features/timeline/filters";
import { createMockTimelineApi } from "@/features/timeline/mocks";
import type { TimelineEventDTO, TimelineFilter } from "@/features/timeline/types";

export const DEFAULT_PAGE_SIZE = 20;

/**
 * "Core" is filtered on the client, so one server page may hold few or no Core events. We keep
 * reading server pages until a full page of matches is collected, but never more than this many
 * requests per click, so a long Cancer/Diabetes history cannot trigger unbounded fetching.
 */
export const MAX_PAGES_PER_LOAD = 5;

export function useTimelineApi(): TimelineApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockTimelineApi() : createLiveTimelineApi(getApiContext())),
    [getApiContext],
  );
}

export interface FilteredPage {
  events: TimelineEventDTO[];
  /** Server offset to request next (counts raw server items, not filtered ones). */
  nextOffset: number;
  hasMore: boolean;
  /** Server total for the filter, or `null` when it cannot be known (Core). */
  total: number | null;
}

export async function fetchFilteredPage(
  api: TimelineApi,
  patientId: string,
  filter: TimelineFilter,
  offset: number,
  pageSize: number,
): Promise<FilteredPage> {
  const category = serverCategory(filter);
  const events: TimelineEventDTO[] = [];
  let nextOffset = offset;
  let hasMore = false;
  let total: number | null = null;

  for (let request = 0; request < MAX_PAGES_PER_LOAD; request += 1) {
    const page = await api.listEvents(patientId, { category, limit: pageSize, offset: nextOffset });
    events.push(...page.items.filter((e) => matchesFilter(e, filter)));
    nextOffset += page.items.length;
    hasMore = page.has_more && page.items.length > 0;
    total = filter === "core" ? null : page.total;
    if (filter !== "core" || !hasMore || events.length >= pageSize) break;
  }
  return { events, nextOffset, hasMore, total };
}

function time(iso: string): number {
  const t = new Date(iso).getTime();
  return Number.isNaN(t) ? 0 : t;
}

/** Newest first; keeps the first copy of an event if a page boundary shifted between requests. */
export function mergeEvents(current: TimelineEventDTO[], incoming: TimelineEventDTO[]): TimelineEventDTO[] {
  const seen = new Set(current.map((e) => e.id));
  const merged = [...current, ...incoming.filter((e) => !seen.has(e.id))];
  return merged.sort(
    (a, b) => time(b.event_time) - time(a.event_time) || time(b.created_at) - time(a.created_at),
  );
}

export type TimelineState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | {
      status: "ready";
      events: TimelineEventDTO[];
      nextOffset: number;
      hasMore: boolean;
      total: number | null;
      loadingMore: boolean;
      loadMoreError: unknown;
    };

export function useTimeline(
  api: TimelineApi,
  patientId: string,
  filter: TimelineFilter,
  pageSize: number = DEFAULT_PAGE_SIZE,
) {
  const [state, setState] = useState<TimelineState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  /** Identifies the current first-page load; stale responses (old filter) are dropped. */
  const generation = useRef(0);

  useEffect(() => {
    const id = ++generation.current;
    setState({ status: "loading" });
    fetchFilteredPage(api, patientId, filter, 0, pageSize).then(
      (page) => {
        if (id !== generation.current) return;
        setState({
          status: "ready",
          events: mergeEvents([], page.events),
          nextOffset: page.nextOffset,
          hasMore: page.hasMore,
          total: page.total,
          loadingMore: false,
          loadMoreError: null,
        });
      },
      (error: unknown) => {
        if (id === generation.current) setState({ status: "error", error });
      },
    );
  }, [api, patientId, filter, pageSize, attempt]);

  const loadMore = useCallback(async () => {
    if (state.status !== "ready" || !state.hasMore || state.loadingMore) return;
    const id = generation.current;
    const offset = state.nextOffset;
    setState((s) => (s.status === "ready" ? { ...s, loadingMore: true, loadMoreError: null } : s));
    try {
      const page = await fetchFilteredPage(api, patientId, filter, offset, pageSize);
      if (id !== generation.current) return;
      setState((s) =>
        s.status === "ready"
          ? {
              ...s,
              events: mergeEvents(s.events, page.events),
              nextOffset: page.nextOffset,
              hasMore: page.hasMore,
              total: page.total,
              loadingMore: false,
            }
          : s,
      );
    } catch (error) {
      if (id !== generation.current) return;
      setState((s) => (s.status === "ready" ? { ...s, loadingMore: false, loadMoreError: error } : s));
    }
  }, [api, patientId, filter, pageSize, state]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  return { state, loadMore, retry };
}
