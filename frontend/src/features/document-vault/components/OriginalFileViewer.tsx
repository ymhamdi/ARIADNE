"use client";

import React, { useEffect, useState } from "react";
import { Alert, Button } from "@/components/ui";
import type { DocumentVaultApi } from "@/features/document-vault/api";
import { describeDocumentError } from "@/features/document-vault/errors";

export interface OriginalFileViewerProps {
  documentId: string;
  api: DocumentVaultApi;
}

/**
 * Shows the original file from an authenticated fetch turned into a short-lived `blob:` URL —
 * never a public link (patient-workspace guide §12). Disabled for the live adapter until D7.
 */
export function OriginalFileViewer({ documentId, api }: OriginalFileViewerProps) {
  const [url, setUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [url]);

  if (!api.canOpenOriginal) {
    return (
      <p className="text-sm text-stone-600">
        Viewing the original file here is not available yet. Use the quoted source text next to
        each item to check it.
      </p>
    );
  }

  async function open() {
    setLoading(true);
    setError(null);
    try {
      const blob = await api.openOriginal(documentId);
      setUrl(URL.createObjectURL(blob));
    } catch (err) {
      const view = describeDocumentError(err);
      setError(`${view.title}: ${view.message}`);
    } finally {
      setLoading(false);
    }
  }

  if (url) {
    return (
      <div className="space-y-2">
        <iframe title="Original document" src={url} className="h-96 w-full rounded-lg border border-stone-200 bg-white" />
        <Button size="sm" variant="ghost" onClick={() => setUrl(null)}>
          Hide original file
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {error && <Alert tone="warning">{error}</Alert>}
      <Button size="sm" variant="secondary" disabled={loading} onClick={() => void open()}>
        {loading ? "Opening…" : "Show original file"}
      </Button>
    </div>
  );
}
