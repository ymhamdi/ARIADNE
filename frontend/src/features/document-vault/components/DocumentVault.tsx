"use client";

import React from "react";
import { Lock } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  DISPLAY,
  LoadingBlock,
  PageHeader,
} from "@/features/patient-dashboard";
import type { DocumentVaultApi } from "@/features/document-vault/api";
import { describeDocumentError } from "@/features/document-vault/errors";
import { isProcessing } from "@/features/document-vault/format";
import { DEFAULT_POLL_INTERVAL_MS, useDocuments } from "@/features/document-vault/hooks";
import { DocumentList } from "@/features/document-vault/components/DocumentList";
import { DocumentUploadForm } from "@/features/document-vault/components/DocumentUploadForm";
import type { DocumentDTO } from "@/features/document-vault/types";

export interface DocumentVaultProps {
  patientId: string;
  api: DocumentVaultApi;
  pollIntervalMs?: number;
}

function summarise(documents: DocumentDTO[]): string {
  const ready = documents.filter((d) => d.job_status === "completed").length;
  const reading = documents.filter((d) => isProcessing(d.job_status)).length;
  const parts = [`${documents.length} ${documents.length === 1 ? "document" : "documents"}`];
  if (ready > 0) parts.push(`${ready} ready to review`);
  if (reading > 0) parts.push(`${reading} being read`);
  return parts.join(" · ");
}

export function DocumentVault({ patientId, api, pollIntervalMs = DEFAULT_POLL_INTERVAL_MS }: DocumentVaultProps) {
  const { state, refresh, retry, polling } = useDocuments(api, patientId, pollIntervalMs);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Document vault"
        title="Your documents"
        description="Upload letters, results and prescriptions. ARIADNE reads them and suggests details for your record, but nothing is added until you check and confirm it."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
        <section aria-labelledby="documents-heading" className="space-y-4 lg:col-span-7 xl:col-span-8">
          <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 border-b border-stone-200/80 pb-3">
            <div>
              <h2 id="documents-heading" className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
                Uploaded documents
              </h2>
              {state.status === "ready" && state.documents.length > 0 && (
                <p className="mt-1 text-xs text-stone-500">{summarise(state.documents)}</p>
              )}
            </div>
            {polling && (
              <p role="status" className="inline-flex items-center gap-2 text-xs text-stone-500">
                <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-sky-500 motion-safe:animate-pulse" />
                Checking for updates…
              </p>
            )}
          </div>

          {state.status === "loading" && <LoadingBlock label="Loading your documents…" rows={3} />}

          {state.status === "error" && (
            <ErrorBlock error={state.error} actionLabel="Try again" onAction={retry} />
          )}

          {state.status === "ready" && (
            <>
              {state.pollError !== null && (
                <ErrorBlock
                  error={state.pollError}
                  title="Could not refresh processing status"
                  actionLabel="Check again"
                  onAction={() => void refresh()}
                />
              )}
              <DocumentList documents={state.documents} />
            </>
          )}
        </section>

        <aside className="space-y-4 lg:col-span-5 xl:col-span-4">
          <DocumentUploadForm patientId={patientId} api={api} onUploaded={() => void refresh()} />
          <div className="flex gap-3 rounded-xl bg-stone-100/80 px-4 py-3.5 text-[13px] leading-relaxed text-stone-600">
            <Lock aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-stone-500" strokeWidth={1.75} />
            <p>
              Your files are stored privately and are never shared through a public link. Details
              read by AI stay marked as unconfirmed until you review them.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}

function ErrorBlock({
  error,
  title,
  actionLabel,
  onAction,
}: {
  error: unknown;
  title?: string;
  actionLabel: string;
  onAction: () => void;
}) {
  const view = describeDocumentError(error);
  return (
    <Alert tone={view.tone} title={title ?? view.title}>
      <p>{view.message}</p>
      <Button variant="secondary" size="sm" className="mt-3" onClick={onAction}>
        {actionLabel}
      </Button>
    </Alert>
  );
}
