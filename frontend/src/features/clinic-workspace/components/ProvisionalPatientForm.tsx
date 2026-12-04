"use client";

import React, { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { Alert, Badge, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ClinicApi } from "@/features/clinic-workspace/api";
import type {
  ClinicianOption,
  ClinicPatientRef,
  PreferredLanguage,
  ProvisionalPatientCreated,
  SexAtBirth,
} from "@/features/clinic-workspace/types";

export interface ProvisionalPatientFormProps {
  api: ClinicApi;
  onRegistered: (patient: ClinicPatientRef) => void;
  /** Clinic clinicians; one may be added as the primary clinician at registration. */
  clinicians?: ClinicianOption[];
  now?: () => Date;
}

const FIELD = "mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm";
const PHONE_RE = /^\+?[0-9 ]{8,16}$/;

export function ProvisionalPatientForm({
  api,
  onRegistered,
  clinicians = [],
  now = () => new Date(),
}: ProvisionalPatientFormProps) {
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [dob, setDob] = useState("");
  const [sex, setSex] = useState<SexAtBirth>("unknown");
  const [language, setLanguage] = useState<PreferredLanguage>("ar");
  const [contactName, setContactName] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [primaryClinician, setPrimaryClinician] = useState("");
  const [copied, setCopied] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState<{ result: ProvisionalPatientCreated; name: string } | null>(null);

  function validate(): string[] {
    const problems: string[] = [];
    if (firstName.trim().length < 2) problems.push("Enter the first name.");
    if (lastName.trim().length < 2) problems.push("Enter the last name.");
    if (!dob) problems.push("Enter the date of birth.");
    else {
      const today = now().toISOString().slice(0, 10);
      const oldest = `${now().getUTCFullYear() - 120}-01-01`;
      if (dob > today) problems.push("The date of birth cannot be in the future.");
      if (dob < oldest) problems.push("Check the date of birth.");
    }
    if (contactPhone && !PHONE_RE.test(contactPhone.trim())) {
      problems.push("The emergency contact phone must contain 8 to 16 digits.");
    }
    return problems;
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setServerError(null);
    const problems = validate();
    setErrors(problems);
    if (problems.length) return;
    setSaving(true);
    try {
      const result = await api.registerProvisionalPatient({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        date_of_birth: dob,
        sex_at_birth: sex,
        preferred_language: language,
        emergency_contact_name: contactName.trim() || null,
        emergency_contact_phone: contactPhone.trim() || null,
        initial_clinician_user_id: primaryClinician || null,
      });
      const name = `${firstName.trim()} ${lastName.trim()}`;
      setCreated({ result, name });
      onRegistered({ patient_id: result.patient_id, label: `${name} (provisional)` });
    } catch (err) {
      setServerError(err instanceof WaselCareApiError ? err.message : "The patient could not be registered.");
    } finally {
      setSaving(false);
    }
  }

  function reset() {
    setCreated(null);
    setFirstName("");
    setLastName("");
    setDob("");
    setContactName("");
    setContactPhone("");
    setPrimaryClinician("");
    setCopied(false);
    setErrors([]);
  }

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  if (created) {
    return (
      <div className="space-y-3">
        <Alert tone="success" title={`${created.name} registered`}>
          <Badge tone="warning">Provisional profile</Badge>
          <p className="mt-2">Give the patient this claim code or let them scan the QR code to link their account:</p>
          <div className="mt-2 flex flex-wrap items-center gap-4">
            <div className="rounded-lg border border-stone-200 bg-white p-2">
              <QRCodeSVG
                value={`${typeof window !== "undefined" ? window.location.origin : ""}/patient/claim?code=${encodeURIComponent(created.result.claim_code)}`}
                size={112}
              />
            </div>
            <p
              className="select-all break-all rounded-md bg-white/70 px-2 py-1 font-mono text-base"
              aria-label="Claim code"
            >
              {created.result.claim_code}
            </p>
          </div>
          <p className="mt-1 text-xs">It is shown only once and works only once.</p>
        </Alert>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => copyCode(created.result.claim_code)}>
            {copied ? "Copied" : "Copy code"}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            Print
          </Button>
          <Button variant="ghost" size="sm" onClick={reset}>
            Register another patient
          </Button>
        </div>
      </div>
    );
  }

  return (
    <form aria-label="Register a provisional patient" onSubmit={submit} noValidate className="space-y-3">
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
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm text-slate-700">
          First name
          <input className={FIELD} value={firstName} onChange={(e) => setFirstName(e.target.value)} />
        </label>
        <label className="text-sm text-slate-700">
          Last name
          <input className={FIELD} value={lastName} onChange={(e) => setLastName(e.target.value)} />
        </label>
        <label className="text-sm text-slate-700">
          Date of birth
          <input type="date" className={FIELD} value={dob} onChange={(e) => setDob(e.target.value)} />
        </label>
        <label className="text-sm text-slate-700">
          Sex at birth
          <select className={FIELD} value={sex} onChange={(e) => setSex(e.target.value as SexAtBirth)}>
            <option value="unknown">Not stated</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
          </select>
        </label>
        <label className="text-sm text-slate-700">
          Preferred language
          <select
            className={FIELD}
            value={language}
            onChange={(e) => setLanguage(e.target.value as PreferredLanguage)}
          >
            <option value="ar">Arabic</option>
            <option value="fr">French</option>
            <option value="en">English</option>
          </select>
        </label>
        <label className="text-sm text-slate-700">
          Primary clinician (optional)
          <select
            className={FIELD}
            value={primaryClinician}
            onChange={(e) => setPrimaryClinician(e.target.value)}
          >
            <option value="">Assign later</option>
            {clinicians.map((c) => (
              <option key={c.user_id} value={c.user_id}>
                {c.display_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-slate-700">
          Emergency contact (optional)
          <input className={FIELD} value={contactName} onChange={(e) => setContactName(e.target.value)} />
        </label>
        <label className="text-sm text-slate-700">
          Emergency contact phone (optional)
          <input
            className={FIELD}
            inputMode="tel"
            value={contactPhone}
            onChange={(e) => setContactPhone(e.target.value)}
          />
        </label>
      </div>
      <Button type="submit" disabled={saving}>
        {saving ? "Registering…" : "Register patient"}
      </Button>
    </form>
  );
}
