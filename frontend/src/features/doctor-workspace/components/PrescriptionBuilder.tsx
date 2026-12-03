"use client";

import React, { useMemo, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import type { DoctorWorkspaceApi } from "@/features/doctor-workspace/api";
import { apiErrorMessage } from "@/features/doctor-workspace/components/errors";
import type {
  AllergyRef,
  PrescriptionCreatedDTO,
  PrescriptionDTO,
  PrescriptionLineCreate,
  Route,
} from "@/features/doctor-workspace/types";

export interface PrescriptionBuilderProps {
  patientId: string;
  api: DoctorWorkspaceApi;
  /** Recorded allergies from the brief (null when not shared with this clinician). */
  allergies?: AllergyRef[] | null;
  encounterId?: string | null;
  now?: () => Date;
  /** The verification code is deliberately not passed on: it is shown once, here. */
  onIssued?: (prescription: PrescriptionDTO) => void;
}

interface LineDraft {
  key: number;
  drug_name: string;
  dose_text: string;
  route: Route;
  frequency: string;
  quantity: string;
  duration_text: string;
  instructions: string;
}

const ROUTES: Record<Route, string> = {
  oral: "Oral",
  topical: "Topical",
  inhaled: "Inhaled",
  subcutaneous: "Subcutaneous",
  intramuscular: "Intramuscular",
  intravenous: "Intravenous",
  other: "Other",
};
const MAX_QUANTITY = 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
const FIELD = "w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm";

let lineKey = 0;
function emptyLine(): LineDraft {
  lineKey += 1;
  return {
    key: lineKey,
    drug_name: "",
    dose_text: "",
    route: "oral",
    frequency: "",
    quantity: "",
    duration_text: "",
    instructions: "",
  };
}

function isoDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

/** Lower-cased words of an allergy label, ignoring "(synthetic)"-style qualifiers. */
function allergyWords(substance: string): string[] {
  return substance
    .toLowerCase()
    .replace(/\(.*?\)/g, " ")
    .split(/[^a-zà-ÿ]+/)
    .filter((w) => w.length >= 4);
}

/**
 * Builds and signs a prescription. Allergy matches are shown as a reminder for the clinician to
 * review; they never block signing and never suggest an alternative (no clinical decisions).
 */
export function PrescriptionBuilder({
  patientId,
  api,
  allergies = null,
  encounterId = null,
  now = () => new Date(),
  onIssued,
}: PrescriptionBuilderProps) {
  const [lines, setLines] = useState<LineDraft[]>(() => [emptyLine()]);
  const [validUntil, setValidUntil] = useState(() => isoDate(new Date(now().getTime() + 30 * DAY_MS)));
  const [confirmed, setConfirmed] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [issued, setIssued] = useState<PrescriptionCreatedDTO | null>(null);
  const [copied, setCopied] = useState<"code" | "number" | null>(null);

  const allergyMatches = useMemo(() => {
    if (!allergies?.length) return [];
    const matches: string[] = [];
    for (const allergy of allergies) {
      const words = allergyWords(allergy.substance);
      if (lines.some((l) => words.some((w) => l.drug_name.toLowerCase().includes(w)))) {
        matches.push(allergy.substance);
      }
    }
    return matches;
  }, [allergies, lines]);

  function patch(key: number, change: Partial<LineDraft>) {
    setLines((current) => current.map((l) => (l.key === key ? { ...l, ...change } : l)));
  }

  function validate(): string[] {
    const problems: string[] = [];
    lines.forEach((line, index) => {
      const n = index + 1;
      if (line.drug_name.trim().length < 2) problems.push(`Line ${n}: enter the medicine name.`);
      if (!line.dose_text.trim()) problems.push(`Line ${n}: enter the dose (e.g. "500 mg").`);
      if (!line.frequency.trim()) problems.push(`Line ${n}: enter how often it is taken.`);
      const qty = Number(line.quantity);
      if (!Number.isInteger(qty) || qty < 1 || qty > MAX_QUANTITY) {
        problems.push(`Line ${n}: quantity must be a whole number from 1 to ${MAX_QUANTITY}.`);
      }
    });
    const today = isoDate(now());
    const maxDate = isoDate(new Date(now().getTime() + 365 * DAY_MS));
    if (!validUntil || validUntil <= today) problems.push("The prescription must be valid after today.");
    else if (validUntil > maxDate) problems.push("Validity cannot exceed one year.");
    if (!confirmed) problems.push("Confirm that you are the prescriber and sign the prescription.");
    return problems;
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setServerError(null);
    const problems = validate();
    setErrors(problems);
    if (problems.length) return;

    const payloadLines: PrescriptionLineCreate[] = lines.map((l) => ({
      drug_name: l.drug_name.trim(),
      dose_text: l.dose_text.trim(),
      route: l.route,
      frequency: l.frequency.trim(),
      prescribed_quantity: Number(l.quantity),
      duration_text: l.duration_text.trim() || null,
      instructions: l.instructions.trim() || null,
    }));
    setSubmitting(true);
    try {
      const result = await api.issuePrescription(patientId, {
        encounter_id: encounterId,
        valid_until: new Date(`${validUntil}T23:59:59`).toISOString(),
        lines: payloadLines,
      });
      setIssued(result);
      onIssued?.(result.prescription);
    } catch (err) {
      setServerError(apiErrorMessage(err, "The prescription could not be issued."));
    } finally {
      setSubmitting(false);
    }
  }

  function reset() {
    setIssued(null);
    setCopied(null);
    setLines([emptyLine()]);
    setConfirmed(false);
    setErrors([]);
  }

  async function copy(what: "code" | "number", text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
    } catch {
      setCopied(null); // Clipboard blocked: the text stays selectable on screen.
    }
  }

  if (issued) {
    const { prescription, verification_code: code } = issued;
    return (
      <Card title="Prescription signed" action={<Badge tone="success">Signed</Badge>}>
        <Alert tone="success" title="Give the patient both the number and the code">
          <dl className="mt-1 space-y-2">
            <div>
              <dt className="text-xs">Prescription number</dt>
              <dd
                className="select-all break-all rounded-md bg-white/70 px-2 py-1 font-mono text-base"
                aria-label="Prescription number"
              >
                {prescription.id}
              </dd>
            </div>
            <div>
              <dt className="text-xs">Verification code (capital and small letters matter)</dt>
              <dd
                className="select-all break-all rounded-md bg-white/70 px-2 py-1 font-mono text-base"
                aria-label="Verification code"
              >
                {code}
              </dd>
            </div>
          </dl>
          <p className="mt-2 text-xs">
            The code is shown only once. The pharmacy needs both to dispense.
          </p>
        </Alert>
        <ul aria-label="Prescribed lines" className="mt-3 list-disc pl-5 text-sm">
          {prescription.lines.map((l) => (
            <li key={l.id}>
              {[`${l.drug_name} ${l.dose_text}`, l.frequency, `qty ${l.prescribed_quantity}`]
                .filter(Boolean)
                .join(" · ")}
            </li>
          ))}
        </ul>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => copy("number", prescription.id)}>
            {copied === "number" ? "Number copied" : "Copy number"}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => copy("code", code)}>
            {copied === "code" ? "Code copied" : "Copy code"}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            Print
          </Button>
          <Button variant="ghost" size="sm" onClick={reset}>
            Write another prescription
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <Card title="New prescription" subtitle="Signed by you; the pharmacy only sees these lines.">
      <form aria-label="Prescription" onSubmit={submit} noValidate className="space-y-4">
        {errors.length > 0 && (
          <Alert tone="danger" title="Please fix the following">
            <ul className="list-disc pl-4">
              {errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          </Alert>
        )}
        {serverError && <Alert tone="danger">{serverError}</Alert>}
        {allergyMatches.length > 0 && (
          <Alert tone="warning" title="Recorded allergy — please review">
            This patient has a recorded allergy to {allergyMatches.join(", ")}. This is a reminder from
            the record, not a clinical decision.
          </Alert>
        )}
        {allergies === null && (
          <p className="text-xs text-slate-500">Allergies are not shared with you for this patient.</p>
        )}

        <ol className="space-y-3" aria-label="Prescription lines">
          {lines.map((line, index) => (
            <li key={line.key} className="rounded-lg border border-slate-200 p-3">
              <fieldset className="grid gap-2 sm:grid-cols-6">
                <legend className="mb-1 text-xs font-semibold text-slate-600">Line {index + 1}</legend>
                <label className="sm:col-span-2 text-xs text-slate-600">
                  Medicine
                  <input
                    className={FIELD}
                    maxLength={200}
                    value={line.drug_name}
                    onChange={(e) => patch(line.key, { drug_name: e.target.value })}
                  />
                </label>
                <label className="text-xs text-slate-600">
                  Dose
                  <input
                    className={FIELD}
                    maxLength={120}
                    value={line.dose_text}
                    onChange={(e) => patch(line.key, { dose_text: e.target.value })}
                  />
                </label>
                <label className="text-xs text-slate-600">
                  Route
                  <select
                    className={FIELD}
                    value={line.route}
                    onChange={(e) => patch(line.key, { route: e.target.value as Route })}
                  >
                    {Object.entries(ROUTES).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-xs text-slate-600">
                  Frequency
                  <input
                    className={FIELD}
                    maxLength={120}
                    value={line.frequency}
                    onChange={(e) => patch(line.key, { frequency: e.target.value })}
                  />
                </label>
                <label className="text-xs text-slate-600">
                  Quantity
                  <input
                    className={FIELD}
                    inputMode="numeric"
                    value={line.quantity}
                    onChange={(e) => patch(line.key, { quantity: e.target.value })}
                  />
                </label>
                <label className="sm:col-span-2 text-xs text-slate-600">
                  Duration (optional)
                  <input
                    className={FIELD}
                    maxLength={120}
                    value={line.duration_text}
                    onChange={(e) => patch(line.key, { duration_text: e.target.value })}
                  />
                </label>
                <label className="sm:col-span-4 text-xs text-slate-600">
                  Instructions (optional)
                  <input
                    className={FIELD}
                    maxLength={1000}
                    value={line.instructions}
                    onChange={(e) => patch(line.key, { instructions: e.target.value })}
                  />
                </label>
              </fieldset>
              {lines.length > 1 && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="mt-2"
                  onClick={() => setLines((c) => c.filter((l) => l.key !== line.key))}
                >
                  Remove line {index + 1}
                </Button>
              )}
            </li>
          ))}
        </ol>
        <Button type="button" variant="secondary" size="sm" onClick={() => setLines((c) => [...c, emptyLine()])}>
          Add a medicine
        </Button>

        <label className="block max-w-xs text-sm text-slate-700">
          Valid until
          <input
            type="date"
            className={FIELD}
            value={validUntil}
            onChange={(e) => setValidUntil(e.target.value)}
          />
        </label>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            className="mt-1"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          I am the prescribing clinician and I sign this prescription.
        </label>
        <Button type="submit" disabled={submitting}>
          {submitting ? "Signing…" : "Sign and issue prescription"}
        </Button>
      </form>
    </Card>
  );
}
