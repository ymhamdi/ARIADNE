"use client";

import React, { useState } from "react";
import { Alert, Badge, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { newIdempotencyKey, type PharmacyApi } from "@/features/pharmacy-workspace/api";
import { applyDispense } from "@/features/pharmacy-workspace/dispense";
import { recordTrustedAction } from "@/features/trust-ledger/actions";
import { RecordTrustSeal } from "@/features/trust-ledger/components/TrustSeal";
import type {
  DispenseEventDTO,
  PharmacyPrescriptionDTO,
  PharmacyPrescriptionLine,
} from "@/features/pharmacy-workspace/types";

export interface DispensePanelProps {
  api: PharmacyApi;
  prescription: PharmacyPrescriptionDTO;
  /** The code this prescription was verified with; the server checks it on every dispense. */
  verificationCode: string;
  onDispensed: (event: DispenseEventDTO) => void;
  /** The server knows better than the screen: reload, and resolve `false` if that failed. */
  onOutdated: () => Promise<boolean>;
  now?: () => Date;
}

const CLOSED = new Set(["cancelled", "expired", "dispensed", "draft"]);

function lineState(line: PharmacyPrescriptionLine): { label: string; tone: "success" | "info" | "neutral" } {
  if (line.remaining_quantity === 0) return { label: "Dispensed", tone: "success" };
  if (line.remaining_quantity < line.prescribed_quantity) return { label: "Partially dispensed", tone: "info" };
  return { label: "Not dispensed yet", tone: "neutral" };
}

export function DispensePanel({
  prescription,
  now = () => new Date(),
  ...lineProps
}: DispensePanelProps) {
  const validUntil = prescription.valid_until ? new Date(prescription.valid_until) : null;
  const expired = validUntil !== null && validUntil.getTime() <= now().getTime();
  const closed = CLOSED.has(prescription.status) || expired;

  return (
    <div className="space-y-3">
      {expired && prescription.status !== "dispensed" && (
        <Alert tone="danger" title="Prescription expired">
          It was valid until {validUntil.toLocaleDateString("en-GB")}. Nothing can be dispensed.
        </Alert>
      )}
      {!expired && CLOSED.has(prescription.status) && prescription.status !== "dispensed" && (
        <Alert tone="danger">This prescription is {prescription.status} and cannot be dispensed.</Alert>
      )}
      <ul aria-label="Prescription lines" className="space-y-3">
        {prescription.lines.map((line) => (
          <DispenseLine key={line.id} prescription={prescription} line={line} disabled={closed} {...lineProps} />
        ))}
      </ul>
    </div>
  );
}

interface DispenseLineProps extends Omit<DispensePanelProps, "now"> {
  line: PharmacyPrescriptionLine;
  disabled: boolean;
}

interface Attempt {
  quantity: number;
  key: string;
}

function DispenseLine({
  api,
  prescription,
  verificationCode,
  line,
  disabled,
  onDispensed,
  onOutdated,
}: DispenseLineProps) {
  const [quantity, setQuantity] = useState("");
  const [message, setMessage] = useState<{ tone: "success" | "warning" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  /** A dispense whose answer was lost. Only the same quantity with the same key may be sent again. */
  const [unanswered, setUnanswered] = useState<Attempt | null>(null);
  /** The last dispense recorded from this line, for its receipt. */
  const [lastDispenseId, setLastDispenseId] = useState<string | null>(null);
  const state = lineState(line);
  const inputId = `qty-${line.id}`;

  function dispense(amount: number) {
    setMessage(null);
    if (!Number.isInteger(amount) || amount < 1) {
      setMessage({ tone: "danger", text: "Enter a whole number of at least 1." });
      return;
    }
    if (amount > line.remaining_quantity) {
      setMessage({ tone: "danger", text: `Only ${line.remaining_quantity} remain on this line.` });
      return;
    }
    void send({ quantity: amount, key: newIdempotencyKey() });
  }

  async function send(attempt: Attempt) {
    setMessage(null);
    setBusy(true);
    try {
      const event = await api.recordDispense(prescription.prescription_id, {
        verification_code: verificationCode,
        prescription_line_id: line.id,
        dispensed_quantity: attempt.quantity,
        idempotency_key: attempt.key,
      });
      const left = applyDispense(prescription, event).lines.find((l) => l.id === line.id)?.remaining_quantity;
      setUnanswered(null);
      setQuantity("");
      setMessage({
        tone: "success",
        text: left
          ? `Dispensed ${attempt.quantity}. ${left} remaining.`
          : `Dispensed ${attempt.quantity}. Line fully dispensed.`,
      });
      onDispensed(event);
      setLastDispenseId(event.id);
      // Receipt AFTER the server recorded the dispense; never blocks it.
      void recordTrustedAction({
        kind: "prescription.dispensed",
        actor: "pharmacist",
        subjectId: event.id,
        payload: {
          dispense_id: event.id,
          prescription_id: prescription.prescription_id,
          prescription_line_id: event.prescription_line_id,
          dispensed_quantity: event.dispensed_quantity,
          dispense_type: event.dispense_type,
          dispensed_at: event.dispensed_at,
        },
      });
    } catch (err) {
      await explain(err, attempt);
    } finally {
      setBusy(false);
    }
  }

  async function explain(err: unknown, attempt: Attempt) {
    if (!(err instanceof WaselCareApiError) || err.status >= 500) {
      setUnanswered(attempt);
      setMessage({
        tone: "warning",
        text: `The server did not confirm this dispense of ${attempt.quantity}. It may or may not be recorded. Check again: it will not be counted twice.`,
      });
      return;
    }
    setUnanswered(null);
    if (err.code === "DUPLICATE_RESOURCE") {
      const reloaded = await onOutdated();
      setQuantity("");
      setMessage({
        tone: "success",
        text: reloaded
          ? `This dispense of ${attempt.quantity} was already recorded. The quantities are up to date.`
          : `This dispense of ${attempt.quantity} was already recorded. Verify the prescription again to see what remains.`,
      });
      return;
    }
    if (err.status === 400 && err.code === "VALIDATION_ERROR") {
      // Over the remaining quantity although the screen allowed it: someone else dispensed meanwhile.
      const reloaded = await onOutdated();
      setMessage({
        tone: "danger",
        text: reloaded
          ? "Nothing was recorded: part of this line was dispensed elsewhere. The quantities are now up to date."
          : `Nothing was recorded. ${err.message}`,
      });
      return;
    }
    setMessage({ tone: "danger", text: err.message });
  }

  return (
    <li className="rounded-lg border border-slate-200 p-3" aria-label={line.drug_name}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-slate-900">
            {line.drug_name} · {line.dose_text}
          </p>
          <p className="text-xs text-slate-500">
            {[line.route, line.frequency, line.duration_text].filter(Boolean).join(" · ")}
          </p>
          {line.instructions && <p className="mt-1 text-xs text-slate-700">{line.instructions}</p>}
        </div>
        <Badge tone={state.tone}>{state.label}</Badge>
      </div>
      <p className="mt-2 text-sm text-slate-700">
        Remaining <strong>{line.remaining_quantity}</strong> of {line.prescribed_quantity}
      </p>
      {message && (
        <Alert tone={message.tone} className="mt-2">
          {message.text}
        </Alert>
      )}
      {message?.tone === "success" && lastDispenseId && <RecordTrustSeal subjectId={lastDispenseId} className="mt-2" />}
      {unanswered && (
        <Button size="sm" className="mt-3" disabled={busy} onClick={() => send(unanswered)}>
          Check this dispense of {unanswered.quantity} again
        </Button>
      )}
      {!unanswered && !disabled && line.remaining_quantity > 0 && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <label htmlFor={inputId} className="text-xs text-slate-600">
            Quantity to dispense
            <input
              id={inputId}
              inputMode="numeric"
              className="mt-1 block w-28 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <Button size="sm" disabled={busy} onClick={() => dispense(Number(quantity))}>
            Dispense
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={busy}
            onClick={() => dispense(line.remaining_quantity)}
          >
            Dispense all remaining ({line.remaining_quantity})
          </Button>
        </div>
      )}
    </li>
  );
}
