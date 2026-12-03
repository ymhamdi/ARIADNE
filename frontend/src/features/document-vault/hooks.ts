"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/lib/auth/auth-context";
import { USE_MOCKS } from "@/features/patient-dashboard";
import { createLiveDocumentVaultApi, type DocumentVaultApi } from "@/features/document-vault/api";
import { isProcessing } from "@/features/document-vault/format";
import { createMockDocumentVaultApi } from "@/features/document-vault/mocks";
import type {
  DocumentDTO,
  ExtractedFactDTO,
  FactReviewRequest,
} from "@/features/document-vault/types";

export const DEFAULT_POLL_INTERVAL_MS = 3000;

export function useDocumentVaultApi(): DocumentVaultApi {
  const { getApiContext } = useAuth();
  return useMemo(
    () => (USE_MOCKS ? createMockDocumentVaultApi() : createLiveDocumentVaultApi(getApiContext())),
    [getApiContext],
  );
}

export type DocumentsState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; documents: DocumentDTO[]; pollError: unknown };

/**
 * Loads the patient's documents and re-polls `GET /patients/{id}/documents` while any job is
 * `queued` or `processing` (patient-workspace guide §9). Polling stops when every job settles,
 * when the component unmounts, or after a failed poll (the user can resume it).
 */
export function useDocuments(
  api: DocumentVaultApi,
  patientId: string,
  pollIntervalMs: number = DEFAULT_POLL_INTERVAL_MS,
) {
  const [state, setState] = useState<DocumentsState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    api.listDocuments(patientId).then(
      (documents) => {
        if (!cancelled) setState({ status: "ready", documents, pollError: null });
      },
      (error: unknown) => {
        if (!cancelled) setState({ status: "error", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [api, patientId, attempt]);

  /** Background refresh: keeps the current list visible while it reloads. */
  const refresh = useCallback(async () => {
    try {
      const documents = await api.listDocuments(patientId);
      if (mounted.current) setState({ status: "ready", documents, pollError: null });
    } catch (error) {
      if (mounted.current) {
        setState((s) => (s.status === "ready" ? { ...s, pollError: error } : { status: "error", error }));
      }
    }
  }, [api, patientId]);

  const pending =
    state.status === "ready" &&
    state.pollError === null &&
    state.documents.some((d) => isProcessing(d.job_status));

  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => void refresh(), pollIntervalMs);
    return () => clearTimeout(timer);
  }, [pending, refresh, pollIntervalMs, state]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  return { state, refresh, retry, polling: pending };
}

export type ReviewState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; document: DocumentDTO | null; facts: ExtractedFactDTO[] };

/**
 * Loads one document's metadata and candidate facts.
 * Contract gap: there is no `GET /documents/{id}`, so metadata comes from the patient's list.
 */
export function useDocumentReview(api: DocumentVaultApi, patientId: string, documentId: string) {
  const [state, setState] = useState<ReviewState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    Promise.all([api.listDocuments(patientId), api.listExtractions(documentId)]).then(
      ([documents, facts]) => {
        if (cancelled) return;
        setState({
          status: "ready",
          document: documents.find((d) => d.id === documentId) ?? null,
          facts,
        });
      },
      (error: unknown) => {
        if (!cancelled) setState({ status: "error", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [api, patientId, documentId, attempt]);

  /** Sends the review and replaces the fact with the server's answer. Throws on failure. */
  const review = useCallback(
    async (factId: string, body: FactReviewRequest) => {
      const updated = await api.reviewFact(factId, body);
      setState((s) =>
        s.status === "ready"
          ? { ...s, facts: s.facts.map((f) => (f.id === updated.id ? updated : f)) }
          : s,
      );
      return updated;
    },
    [api],
  );

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  return { state, review, retry };
}
