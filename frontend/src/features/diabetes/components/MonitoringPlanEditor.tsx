import React, { useEffect, useState } from "react";
import { Alert, Button, ProvenanceBadge } from "@/components/ui";
import type {
  DiabetesProfileDTO,
  DiabetesProfileUpdate,
  DiabetesType,
} from "@/features/diabetes/types";

interface MonitoringPlanEditorProps {
  profile: DiabetesProfileDTO | null;
  isClinicianEditor: boolean;
  onSaveProfile: (payload: DiabetesProfileUpdate) => Promise<void>;
}

const DIABETES_TYPE_LABEL: Record<DiabetesType, string> = {
  type_1: "Type 1 diabetes",
  type_2: "Type 2 diabetes",
  gestational: "Gestational diabetes",
  other: "Other diabetes",
};

export function MonitoringPlanEditor({
  profile,
  isClinicianEditor,
  onSaveProfile,
}: MonitoringPlanEditorProps) {
  const [editing, setEditing] = useState(false);
  const [diabetesType, setDiabetesType] = useState<DiabetesType>(profile?.diabetes_type ?? "type_2");
  const [targetMin, setTargetMin] = useState(
    profile?.target_fasting_min !== null && profile?.target_fasting_min !== undefined
      ? String(profile.target_fasting_min)
      : "",
  );
  const [targetMax, setTargetMax] = useState(
    profile?.target_fasting_max !== null && profile?.target_fasting_max !== undefined
      ? String(profile.target_fasting_max)
      : "",
  );
  const [instructions, setInstructions] = useState(
    profile?.monitoring_plan?.frequency_instructions ?? "",
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDiabetesType(profile?.diabetes_type ?? "type_2");
    setTargetMin(
      profile?.target_fasting_min !== null && profile?.target_fasting_min !== undefined
        ? String(profile.target_fasting_min)
        : "",
    );
    setTargetMax(
      profile?.target_fasting_max !== null && profile?.target_fasting_max !== undefined
        ? String(profile.target_fasting_max)
        : "",
    );
    setInstructions(profile?.monitoring_plan?.frequency_instructions ?? "");
  }, [profile]);

  async function handleSave(event: React.FormEvent) {
    event.preventDefault();
    const parsedMin = targetMin.trim() ? Number(targetMin) : null;
    const parsedMax = targetMax.trim() ? Number(targetMax) : null;
    if (parsedMin !== null && (!Number.isFinite(parsedMin) || parsedMin <= 0)) {
      setError("Target fasting minimum must be greater than 0.");
      return;
    }
    if (parsedMax !== null && (!Number.isFinite(parsedMax) || parsedMax <= 0)) {
      setError("Target fasting maximum must be greater than 0.");
      return;
    }
    if (parsedMin !== null && parsedMax !== null && parsedMax <= parsedMin) {
      setError("Target fasting maximum must exceed target minimum.");
      return;
    }

    setError(null);
    setSaving(true);
    try {
      await onSaveProfile({
        diabetes_type: diabetesType,
        target_fasting_min: parsedMin,
        target_fasting_max: parsedMax,
        frequency_instructions: instructions.trim() || undefined,
      });
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save monitoring plan.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold text-slate-900">
            Diabetes profile & monitoring plan
          </h3>
          {profile && <ProvenanceBadge status={profile.verification_status} />}
        </div>
        {isClinicianEditor && !editing && (
          <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
            {profile ? "Edit target range & plan" : "Set target range & plan"}
          </Button>
        )}
      </div>

      {!editing && !profile && (
        <p className="text-sm text-slate-500">
          Monitoring plan and target fasting range are pending clinician setup.
        </p>
      )}

      {!editing && profile && (
        <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-xs text-slate-500">Diabetes type</dt>
            <dd className="font-medium text-slate-900">
              {DIABETES_TYPE_LABEL[profile.diabetes_type]}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Clinician fasting target</dt>
            <dd className="font-medium text-slate-900">
              {profile.target_fasting_min !== null && profile.target_fasting_max !== null
                ? `${profile.target_fasting_min} – ${profile.target_fasting_max} mg/dL`
                : "Not defined yet"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Monitoring schedule</dt>
            <dd className="font-medium text-slate-900">
              {profile.monitoring_plan?.frequency_instructions ?? "Pending clinician instructions"}
            </dd>
          </div>
        </dl>
      )}

      {editing && isClinicianEditor && (
        <form onSubmit={handleSave} noValidate className="space-y-3">
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="diabetes-type" className="block text-xs font-medium text-slate-700">
                Diabetes type
              </label>
              <select
                id="diabetes-type"
                value={diabetesType}
                onChange={(e) => setDiabetesType(e.target.value as DiabetesType)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                {(Object.keys(DIABETES_TYPE_LABEL) as DiabetesType[]).map((key) => (
                  <option key={key} value={key}>
                    {DIABETES_TYPE_LABEL[key]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="target-min" className="block text-xs font-medium text-slate-700">
                Fasting target min (mg/dL)
              </label>
              <input
                id="target-min"
                type="number"
                step="0.1"
                value={targetMin}
                onChange={(e) => setTargetMin(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="target-max" className="block text-xs font-medium text-slate-700">
                Fasting target max (mg/dL)
              </label>
              <input
                id="target-max"
                type="number"
                step="0.1"
                value={targetMax}
                onChange={(e) => setTargetMax(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
          <div>
            <label htmlFor="plan-instructions" className="block text-xs font-medium text-slate-700">
              Monitoring instructions
            </label>
            <textarea
              id="plan-instructions"
              rows={2}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="e.g. Record fasting glucose each morning before breakfast."
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setEditing(false)}>
              Cancel
            </Button>
            <Button type="submit" size="sm" disabled={saving}>
              {saving ? "Saving…" : "Save monitoring plan"}
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
