"use client";

import React, { useState } from "react";
import { CloudUpload, FileText, X } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import { DISPLAY, FOCUS, SURFACE } from "@/features/patient-dashboard";
import type { DocumentVaultApi } from "@/features/document-vault/api";
import { describeDocumentError } from "@/features/document-vault/errors";
import {
  DOCUMENT_TYPE_LABELS,
  DOCUMENT_TYPES,
  formatBytes,
  validateUploadFile,
} from "@/features/document-vault/format";
import type { DocumentType } from "@/features/document-vault/types";

export interface DocumentUploadFormProps {
  patientId: string;
  api: DocumentVaultApi;
  /** Called after the server accepted the upload, so the list can refresh and start polling. */
  onUploaded: () => void;
}

const LABEL = "mb-1.5 block text-sm font-medium text-stone-700";
const INPUT = `w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-brand-600 ${FOCUS}`;

export function DocumentUploadForm({ patientId, api, onUploaded }: DocumentUploadFormProps) {
  const [file, setFile] = useState<File | null>(null);
  const [documentType, setDocumentType] = useState<DocumentType | "">("");
  const [title, setTitle] = useState("");
  const [documentDate, setDocumentDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  /** Changing the key clears the native file input after a successful upload. */
  const [formKey, setFormKey] = useState(0);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    const fileError = validateUploadFile(file);
    if (fileError) return setError({ title: "Check the file", message: fileError });
    if (!documentType) return setError({ title: "Check your entries", message: "Choose the type of document." });

    setSubmitting(true);
    try {
      await api.uploadDocument(patientId, {
        file: file as File,
        document_type: documentType,
        title,
        document_date: documentDate || undefined,
      });
      setSuccess(
        "Uploaded. Your document is stored privately and is now being read. You will be able to review what was found once it is ready.",
      );
      setFile(null);
      setDocumentType("");
      setTitle("");
      setDocumentDate("");
      setFormKey((k) => k + 1);
      onUploaded();
    } catch (err) {
      const view = describeDocumentError(err);
      setError({ title: view.title, message: view.message });
    } finally {
      setSubmitting(false);
    }
  }

  function handleDrop(e: React.DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) setFile(dropped);
  }

  function clearFile() {
    setFile(null);
    setFormKey((k) => k + 1);
  }

  return (
    <section aria-labelledby="upload-heading" className={`${SURFACE} p-5 sm:p-6`}>
      <h2 id="upload-heading" className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
        Add a document
      </h2>
      <p className="mt-1 text-sm text-stone-500">PDF, PNG or JPEG, up to 20 MB.</p>

      {error && (
        <Alert tone="warning" title={error.title} className="mt-4">
          {error.message}
        </Alert>
      )}
      {success && (
        <Alert tone="success" title="Upload received" className="mt-4">
          {success}
        </Alert>
      )}

      <form key={formKey} aria-label="Upload a document" onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div className="space-y-2">
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`flex cursor-pointer flex-col items-center rounded-xl border-[1.5px] border-dashed px-4 text-center transition-colors focus-within:ring-2 focus-within:ring-brand-500/60 focus-within:ring-offset-2 ${
              file ? "py-4" : "py-7"
            } ${dragging ? "border-brand-500 bg-brand-50/60" : "border-stone-300 bg-stone-50/60 hover:border-stone-400"}`}
          >
            {!file && (
              <span
                aria-hidden="true"
                className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-white text-brand-700 shadow-[0_1px_2px_rgba(41,37,36,0.08)]"
              >
                <CloudUpload className="h-5 w-5" strokeWidth={1.75} />
              </span>
            )}
            <span className="text-sm font-medium text-stone-800">
              {file ? "Choose a different file" : "Drop a file here, or "}
              {!file && <span className="text-brand-700 underline underline-offset-4">browse</span>}
            </span>
            <input
              id="doc-file"
              type="file"
              aria-label="File"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="sr-only"
            />
          </label>
          {file && (
            <div className="flex items-center gap-3 rounded-lg border border-stone-200 bg-white px-3 py-2.5">
              <FileText aria-hidden="true" className="h-5 w-5 shrink-0 text-stone-500" strokeWidth={1.75} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-stone-900">{file.name}</p>
                <p className="text-xs text-stone-500">{formatBytes(file.size)}</p>
              </div>
              <button
                type="button"
                onClick={clearFile}
                aria-label={`Remove ${file.name}`}
                className={`rounded-md p-1 text-stone-500 hover:bg-stone-100 hover:text-stone-800 ${FOCUS}`}
              >
                <X aria-hidden="true" className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
          <div>
            <label htmlFor="doc-type" className={LABEL}>
              Document type
            </label>
            <select
              id="doc-type"
              value={documentType}
              onChange={(e) => setDocumentType(e.target.value as DocumentType | "")}
              className={INPUT}
            >
              <option value="">Choose a type…</option>
              {DOCUMENT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {DOCUMENT_TYPE_LABELS[t]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="doc-date" className={LABEL}>
              Date on the document (optional)
            </label>
            <input
              id="doc-date"
              type="date"
              value={documentDate}
              onChange={(e) => setDocumentDate(e.target.value)}
              className={INPUT}
            />
          </div>
        </div>
        <div>
          <label htmlFor="doc-title" className={LABEL}>
            Title (optional)
          </label>
          <input
            id="doc-title"
            type="text"
            maxLength={255}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Discharge letter, March"
            className={INPUT}
          />
        </div>
        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? "Uploading…" : "Upload document"}
        </Button>
      </form>
    </section>
  );
}
