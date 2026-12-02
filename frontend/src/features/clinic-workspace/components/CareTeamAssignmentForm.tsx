"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import type { ClinicApi } from "@/features/clinic-workspace/api";
import type { ClinicianOption } from "@/features/clinic-workspace/types";
import type { DataCategory } from "@/lib/types/contracts";

export interface CareTeamAssignmentFormProps {
  api: ClinicApi;
  patientId: string | null;
  organizationId: string;
  clinicians: ClinicianOption[];
}

const CATEGORY_LABELS: Record<DataCategory, string> = {
  profile: "Profile",
  allergies: "Allergies",
  general_conditions: "General conditions",
  observations: "Observations",
  documents: "Documents",
  medications: "Medications",
  prescriptions: "Prescriptions",
  encounters: "Consultations",
  care_tasks: "Care tasks",
  appointments: "Appointments",
  cancer: "Oncology record",
  diabetes: "Diabetes record",
};

const BASE: DataCategory[] = [
  "profile",
  "allergies",
  "general_conditions",
  "observations",
  "documents",
  "medications",
  "prescriptions",
  "encounters",
  "care_tasks",
  "appointments",
];

/** Suggested starting scopes. Condition records are only included for the matching specialty. */
export const ROLE_PRESETS: Record<string, { label: string; categories: DataCategory[] }> = {
  general_practitioner: { label: "General practitioner", categories: BASE },
  endocrinologist: { label: "Endocrinologist", categories: [...BASE, "diabetes"] },
  oncologist: { label: "Oncologist", categories: [...BASE, "cancer"] },
  consultant: { label: "Consultant (profile only)", categories: ["profile"] },
};

export function CareTeamAssignmentForm({
  api,
  patientId,
  organizationId,
  clinicians,
}: CareTeamAssignmentFormProps) {
  const [clinicianId, setClinicianId] = useState("");
  const [role, setRole] = useState("general_practitioner");
  const [categories, setCategories] = useState<Set<DataCategory>>(
    () => new Set(ROLE_PRESETS.general_practitioner.categories),
  );
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  function chooseRole(next: string) {
    setRole(next);
    setCategories(new Set(ROLE_PRESETS[next].categories));
  }

  function toggle(category: DataCategory) {
    setCategories((current) => {
      const next = new Set(current);
      if (next.has(category)) next.delete(category);
      else next.add(category);
      return next;
    });
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setResult(null);
    if (!patientId) return setResult({ tone: "danger", text: "Choose a patient first." });
    if (!clinicianId) return setResult({ tone: "danger", text: "Choose a clinician." });
    if (categories.size === 0) return setResult({ tone: "danger", text: "Allow at least one category." });
    setSaving(true);
    try {
      await api.assignCareTeam(patientId, {
        clinician_user_id: clinicianId,
        organization_id: organizationId,
        relationship_role: role,
        allowed_categories: (Object.keys(CATEGORY_LABELS) as DataCategory[]).filter((c) => categories.has(c)),
      });
      const name = clinicians.find((c) => c.user_id === clinicianId)?.display_name ?? "Clinician";
      setResult({ tone: "success", text: `${name} added to the care team.` });
    } catch (err) {
      setResult({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The care team could not be updated.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form aria-label="Assign a care team member" onSubmit={submit} noValidate className="space-y-3">
      {result && <Alert tone={result.tone}>{result.text}</Alert>}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm text-slate-700">
          Clinician
          <select
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            value={clinicianId}
            onChange={(e) => setClinicianId(e.target.value)}
          >
            <option value="">Choose…</option>
            {clinicians.map((c) => (
              <option key={c.user_id} value={c.user_id}>
                {c.display_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-slate-700">
          Role for this patient
          <select
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            value={role}
            onChange={(e) => chooseRole(e.target.value)}
          >
            {Object.entries(ROLE_PRESETS).map(([value, preset]) => (
              <option key={value} value={value}>
                {preset.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <fieldset>
        <legend className="text-sm font-medium text-slate-700">What this clinician may see</legend>
        <div className="mt-2 grid gap-1 sm:grid-cols-3">
          {(Object.keys(CATEGORY_LABELS) as DataCategory[]).map((category) => (
            <label key={category} className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={categories.has(category)}
                onChange={() => toggle(category)}
              />
              {CATEGORY_LABELS[category]}
            </label>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-500">
          The patient can see every care-team link in their access history.
        </p>
      </fieldset>
      <Button type="submit" disabled={saving || !patientId}>
        {saving ? "Saving…" : "Add to care team"}
      </Button>
    </form>
  );
}
