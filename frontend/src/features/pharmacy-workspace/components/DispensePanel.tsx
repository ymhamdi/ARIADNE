"use client";

import React, { useState } from "react";
import { Alert, Badge, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import { newIdempotencyKey, type PharmacyApi } from "@/features/pharmacy-workspace/api";
import type {
  DispenseEventDTO,
  PharmacyPrescriptionDTO,
  PharmacyPrescriptionLine,
} from "@/features/pharmacy-workspace/types";

export interface DispensePanelProps {
  api: PharmacyApi;
  prescription: PharmacyPrescriptionDTO;
  onDispensed: (event: DispenseEventDTO, updated: PharmacyPrescriptionDTO) => void;
  now?: () => Date;
}

const CLOSED = new Set(["cancelled", "expired", "dispensed", "draft"]);

function lineState(line: PharmacyPrescriptionLine): { label: string; tone: "success" | "info" | "neutral" } {
  if (line.remaining_quantity === 0) return { label: "Dispensed", tone: "success" };
  if (line.remaining_quantity < line.prescribed_quantity) return { label: "Partially dispensed", tone: "info" };
  return { label: "Not dispensed yet", tone: "neutral" };
}

export function DispensePanel({ api, prescription, onDispensed, now = () => new Date() }: DispensePanelProps) {
  const expired = new Date(prescription.valid_until).getTime() < now().getTime();
  const closed = CLOSED.has(prescription.status) || expired;

  return (
    <div className="space-y-3">
      {expired && prescription.status !== "dispensed" && (
        <Alert tone="danger" title="Prescription expired">
          It was valid until {new Date(prescription.valid_until).toLocaleDateString("en-GB")}. Nothing can
          be dispensed.
        </Alert>
      )}
      {!expired && CLOSED.has(prescription.status) && prescription.status !== "dispensed" && (
        <Alert tone="danger">This prescription is {prescription.status} and cannot be dispensed.</Alert>
      )}
      <ul aria-label="Prescription lines" className="space-y-3">
        {prescription.lines.map((line) => (
          <DispenseLine
            key={line.line_id}
            api={api}
            prescription={prescription}
            line={line}
            disabled={closed}
            onDispensed={onDispensed}
          />
        ))}
      </ul>
    </div>
  );
}

interface DispenseLineProps {
  api: PharmacyApi;
  prescription: PharmacyPrescriptionDTO;
  line: PharmacyPrescriptionLine;
  disabled: boolean;
  onDispensed: DispensePanelProps["onDispensed"];
}

function DispenseLine({ api, prescription, line, disabled, onDispensed }: DispenseLineProps) {
  const [quantity, setQuantity] = useState("");
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const state = lineState(line);
  const inputId = `qty-${line.line_id}`;

  async function dispense(amount: number) {
    setMessage(null);
    if (!Number.isInteger(amount) || amount < 1) {
      setMessage({ tone: "danger", text: "Enter a whole number of at least 1." });
      return;
    }
    if (amount > line.remaining_quantity) {
      setMessage({ tone: "danger", text: `Only ${line.remaining_quantity} remain on this line.` });
      return;
    }
    setBusy(true);
    try {
      const event = await api.recordDispense(prescription.prescription_id, {
        line_id: line.line_id,
        dispensed_quantity: amount,
        idempotency_key: newIdempotencyKey(),
      });
      const updated: PharmacyPrescriptionDTO = {
        ...prescription,
        status: event.prescription_status,
        lines: prescription.lines.map((l) =>
          l.line_id === line.line_id ? { ...l, remaining_quantity: event.remaining_quantity } : l,
        ),
      };
      setQuantity("");
      setMessage({
        tone: "success",
        text:
          event.remaining_quantity === 0
            ? `Dispensed ${amount}. Line fully dispensed.`
            : `Dispensed ${amount}. ${event.remaining_quantity} remaining.`,
      });
      onDispensed(event, updated);
    } catch (err) {
      setMessage({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The dispense could not be recorded.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="rounded-lg border border-slate-200 p-3" aria-label={line.drug_name}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-slate-900">
            {line.drug_name} · {line.dose_text}
          </p>
          <p className="text-xs text-slate-500">
            {line.route} · {line.frequency}
          </p>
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
      {!disabled && line.remaining_quantity > 0 && (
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
