"use client";

import React, { useEffect, useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import type { CoordinationApi } from "@/features/care-coordination";
import type { ClinicApi } from "@/features/clinic-workspace/api";
import { AppointmentScheduler } from "@/features/clinic-workspace/components/AppointmentScheduler";
import { CareTeamAssignmentForm } from "@/features/clinic-workspace/components/CareTeamAssignmentForm";
import { ProvisionalPatientForm } from "@/features/clinic-workspace/components/ProvisionalPatientForm";
import type { ClinicianOption, ClinicPatientRef } from "@/features/clinic-workspace/types";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export interface ClinicWorkspaceProps {
  api: ClinicApi;
  coordinationApi: CoordinationApi;
  organizationId: string | null;
  now?: () => Date;
}

export function ClinicWorkspace({ api, coordinationApi, organizationId, now }: ClinicWorkspaceProps) {
  const [patients, setPatients] = useState<ClinicPatientRef[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [manualId, setManualId] = useState("");
  const [manualError, setManualError] = useState<string | null>(null);
  const [clinicians, setClinicians] = useState<ClinicianOption[]>([]);
  const [cliniciansError, setCliniciansError] = useState<string | null>(null);

  useEffect(() => {
    if (!organizationId) return;
    let alive = true;
    api
      .listClinicians(organizationId)
      .then((list) => alive && setClinicians(list))
      .catch(() => alive && setCliniciansError("The clinic's clinicians could not be loaded."));
    return () => {
      alive = false;
    };
  }, [api, organizationId]);

  if (!organizationId) {
    return (
      <Alert tone="warning" title="No clinic selected">
        Choose your clinic workspace (Switch Role) before registering patients or booking visits.
      </Alert>
    );
  }

  function addPatient(patient: ClinicPatientRef) {
    setPatients((current) =>
      current.some((p) => p.patient_id === patient.patient_id) ? current : [...current, patient],
    );
    setSelected(patient.patient_id);
  }

  function selectManualId() {
    const id = manualId.trim();
    if (!UUID_RE.test(id)) {
      setManualError("Paste the full patient identifier (36 characters).");
      return;
    }
    setManualError(null);
    addPatient({ patient_id: id, label: `Patient ${id.slice(0, 8)}…` });
    setManualId("");
  }

  const current = patients.find((p) => p.patient_id === selected) ?? null;
  const demo = api.isMock || coordinationApi.isMock;

  return (
    <div className="space-y-4">
      <Alert tone="info" title="Clinic staff view">
        You manage registration, care teams and appointments. Clinical notes, documents and condition
        records are not available here.
      </Alert>

      <Card
        title="Working with"
        subtitle="Choose a patient registered in this session, or paste a patient identifier."
        action={demo ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
      >
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm text-slate-700">
            Patient
            <select
              className="mt-1 block min-w-64 rounded-md border border-slate-300 px-3 py-2 text-sm"
              value={selected ?? ""}
              onChange={(e) => setSelected(e.target.value || null)}
            >
              <option value="">No patient selected</option>
              {patients.map((p) => (
                <option key={p.patient_id} value={p.patient_id}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm text-slate-700">
            Patient ID (chart UUID)
            <input
              className="mt-1 block w-80 rounded-md border border-slate-300 px-3 py-2 font-mono text-sm"
              placeholder="Copy from Patient → About you"
              value={manualId}
              onChange={(e) => setManualId(e.target.value)}
            />
          </label>
          <Button variant="secondary" size="sm" onClick={selectManualId}>
            Use this patient
          </Button>
        </div>
        {manualError && <p className="mt-2 text-sm text-rose-700">{manualError}</p>}
        {current && <p className="mt-2 text-sm text-slate-600">Selected: {current.label}</p>}
      </Card>

      {cliniciansError && <Alert tone="danger">{cliniciansError}</Alert>}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Register a new patient" subtitle="Creates a provisional profile the patient claims later.">
          <ProvisionalPatientForm api={api} onRegistered={addPatient} clinicians={clinicians} now={now} />
        </Card>
        <Card title="Care team" subtitle={current ? current.label : "Select a patient first."}>
          <CareTeamAssignmentForm
            api={api}
            patientId={selected}
            organizationId={organizationId}
            clinicians={clinicians}
          />
        </Card>
      </div>

      <Card title="Appointments" subtitle={current ? current.label : "Select a patient first."}>
        <AppointmentScheduler
          coordinationApi={coordinationApi}
          patientId={selected}
          clinicians={clinicians}
          now={now}
        />
      </Card>
    </div>
  );
}
