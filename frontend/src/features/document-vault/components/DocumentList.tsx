import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  File,
  FileText,
  FlaskConical,
  FolderOpen,
  Microscope,
  Pill,
  ScanLine,
  Send,
  type LucideIcon,
} from "lucide-react";
import { EmptyState, FOCUS, SURFACE, formatDateTime } from "@/features/patient-dashboard";
import { DOCUMENT_TYPE_LABELS, formatBytes } from "@/features/document-vault/format";
import { ProcessingStatusBadge } from "@/features/document-vault/components/ProcessingStatusBadge";
import type { DocumentDTO, DocumentType } from "@/features/document-vault/types";

const TYPE_ICONS: Record<DocumentType, LucideIcon> = {
  discharge_summary: FileText,
  lab_report: FlaskConical,
  imaging_report: ScanLine,
  prescription: Pill,
  referral_letter: Send,
  pathology_report: Microscope,
  other: File,
};

function StatusHint({ document }: { document: DocumentDTO }) {
  switch (document.job_status) {
    case "completed":
      return (
        <Link
          href={`/patient/documents/${encodeURIComponent(document.id)}`}
          className={`inline-flex items-center gap-1 rounded-md bg-brand-700 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-brand-600 ${FOCUS}`}
        >
          Review what was found
          <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
        </Link>
      );
    case "failed":
      return <p className="text-sm text-stone-600">Try uploading a clearer copy.</p>;
    case "needs_manual_review":
      return (
        <p className="text-sm leading-relaxed text-stone-600">
          Automatic reading was not reliable enough, so nothing was extracted. The file itself is
          stored safely.
        </p>
      );
    default:
      return null;
  }
}

export function DocumentList({ documents }: { documents: DocumentDTO[] }) {
  if (documents.length === 0) {
    return (
      <EmptyState icon={<FolderOpen />} title="You have not uploaded any documents yet.">
        Add a letter, a lab result or a prescription and ARIADNE will read it for you.
      </EmptyState>
    );
  }

  return (
    <ul aria-label="Your documents" className={`${SURFACE} divide-y divide-stone-100`}>
      {documents.map((d) => {
        const Icon = TYPE_ICONS[d.document_type] ?? File;
        return (
          <li key={d.id} aria-label={d.title} className="flex gap-4 p-4 sm:p-5">
            <span
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-stone-100 text-stone-600"
            >
              <Icon className="h-5 w-5" strokeWidth={1.75} />
            </span>
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-col gap-1.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                <div className="min-w-0">
                  <p className="truncate text-[15px] font-medium text-stone-900">{d.title}</p>
                  <p className="mt-0.5 text-xs text-stone-500">
                    {DOCUMENT_TYPE_LABELS[d.document_type] ?? d.document_type} · uploaded{" "}
                    {formatDateTime(d.uploaded_at)} · {formatBytes(d.byte_size)}
                  </p>
                </div>
                <div className="shrink-0">
                  <ProcessingStatusBadge status={d.job_status} />
                </div>
              </div>
              <StatusHint document={d} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
