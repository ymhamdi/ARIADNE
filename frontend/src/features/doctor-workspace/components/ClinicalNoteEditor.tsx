"use client";

import React, { useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { apiErrorMessage } from "@/features/doctor-workspace/components/errors";
import type { ClinicalNoteDTO, EncounterType, NoteType } from "@/features/doctor-workspace/types";

export interface ClinicalNoteEditorProps {
  patientId: string;
  api: DoctorWorkspaceApi;
  encounterType?: EncounterType;
  now?: () => Date;
  onSigned?: (note: ClinicalNoteDTO) => void;
}

const MIN_BODY = 10;
const MAX_BODY = 20000;
const NOTE_TYPES: Record<Exclude<NoteType, "addendum">, string> = {
  consultation: "Consultation note",
  progress: "Progress note",
  discharge_summary: "Discharge summary",
};

/**
 * Writes a clinician-authored note. Only explicit, confirmed signing persists anything: there is no
 * auto-save and no AI auto-fill, so nothing unsigned or machine-written can become a clinical record.
 */
export function ClinicalNoteEditor({
  patientId,
  api,
  encounterType = "consultation",
  now = () => new Date(),
  onSigned,
}: ClinicalNoteEditorProps) {
  const [noteType, setNoteType] = useState<Exclude<NoteType, "addendum">>("consultation");
  const [body, setBody] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [signing, setSigning] = useState(false);
  const [signed, setSigned] = useState<ClinicalNoteDTO | null>(null);

  async function sign(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (body.trim().length < MIN_BODY) {
      setError(`Write at least ${MIN_BODY} characters before signing.`);
      return;
    }
    if (!confirmed) {
      setError("Confirm that you reviewed the note and sign it as its author.");
      return;
    }
    setSigning(true);
    try {
      const encounter = await api.createEncounter(patientId, {
        encounter_type: encounterType,
        start_at: now().toISOString(),
      });
      const note = await api.createNote(encounter.id, {
        note_type: noteType,
        body: body.trim(),
        signature_status: "signed",
      });
      setSigned(note);
      onSigned?.(note);
    } catch (err) {
      setError(apiErrorMessage(err, "The note could not be signed."));
    } finally {
      setSigning(false);
    }
  }

  if (signed) {
    return (
      <Card title={NOTE_TYPES[noteType]} action={<Badge tone="success">Signed</Badge>}>
        <Alert tone="success" title="Note signed and locked">
          Signed notes cannot be edited. Corrections are added as a new signed addendum.
        </Alert>
        <p className="mt-3 whitespace-pre-wrap text-sm text-slate-800">{signed.body}</p>
      </Card>
    );
  }

  return (
    <Card title="Consultation note" subtitle="Nothing is saved until you sign.">
      <form aria-label="Clinical note" onSubmit={sign} noValidate className="space-y-3">
        {error && <Alert tone="danger">{error}</Alert>}
        <div>
          <label htmlFor="note-type" className="mb-1 block text-sm font-medium text-slate-700">
            Note type
          </label>
          <select
            id="note-type"
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            value={noteType}
            onChange={(e) => setNoteType(e.target.value as typeof noteType)}
          >
            {Object.entries(NOTE_TYPES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="note-body" className="mb-1 block text-sm font-medium text-slate-700">
            Note
          </label>
          <textarea
            id="note-body"
            rows={8}
            maxLength={MAX_BODY}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
          <p className="mt-1 text-xs text-slate-500">
            {body.length.toLocaleString("en-GB")} / {MAX_BODY.toLocaleString("en-GB")} characters
          </p>
        </div>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            className="mt-1"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          I reviewed this note and sign it as its author. Signed notes become immutable.
        </label>
        <Button type="submit" disabled={signing}>
          {signing ? "Signing…" : "Sign note"}
        </Button>
      </form>
    </Card>
  );
}
