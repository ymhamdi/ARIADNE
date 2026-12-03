"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Alert, Button } from "@/components/ui";
import { WaselCareApiError } from "@/lib/api-client/client";
import {
  formatDateTime,
  localInputToIso,
  type AppointmentChannel,
  type AppointmentDTO,
  type CoordinationApi,
} from "@/features/care-coordination";
import type { ClinicianOption } from "@/features/clinic-workspace/types";

export interface AppointmentSchedulerProps {
  coordinationApi: CoordinationApi;
  patientId: string | null;
  clinicians: ClinicianOption[];
  defaultLocation?: string;
  now?: () => Date;
}

const FIELD = "mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

export function AppointmentScheduler({
  coordinationApi,
  patientId,
  clinicians,
  defaultLocation = "",
  now = () => new Date(),
}: AppointmentSchedulerProps) {
  const [clinicianId, setClinicianId] = useState("");
  const [startLocal, setStartLocal] = useState("");
  const [duration, setDuration] = useState(30);
  const [channel, setChannel] = useState<AppointmentChannel>("in_person");
  const [location, setLocation] = useState(defaultLocation);
  const [reason, setReason] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [upcoming, setUpcoming] = useState<AppointmentDTO[] | null>(null);

  const loadUpcoming = useCallback(async () => {
    if (!patientId) return setUpcoming(null);
    try {
      setUpcoming(await coordinationApi.listAppointments(patientId, true));
    } catch {
      setUpcoming(null);
    }
  }, [coordinationApi, patientId]);

  useEffect(() => {
    void loadUpcoming();
  }, [loadUpcoming]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setResult(null);
    const startIso = localInputToIso(startLocal);
    const problems: string[] = [];
    if (!patientId) problems.push("Choose a patient first.");
    if (!startIso) problems.push("Choose the date and time.");
    else if (new Date(startIso).getTime() <= now().getTime()) problems.push("The appointment must be in the future.");
    if (channel === "in_person" && !location.trim()) problems.push("In-person appointments need a location.");
    if (problems.length || !patientId || !startIso) {
      setResult({ tone: "danger", text: problems.join(" ") });
      return;
    }
    setSaving(true);
    try {
      const appointment = await coordinationApi.createAppointment(patientId, {
        start_at: startIso,
        duration_minutes: duration,
        channel,
        location: channel === "in_person" ? location.trim() : null,
        reason: reason.trim() || null,
        clinician_user_id: clinicianId || null,
      });
      setResult({ tone: "success", text: `Appointment booked for ${formatDateTime(appointment.start_at)}.` });
      setStartLocal("");
      setReason("");
      await loadUpcoming();
    } catch (err) {
      setResult({
        tone: "danger",
        text: err instanceof WaselCareApiError ? err.message : "The appointment could not be booked.",
      });
    } finally {
      setSaving(false);
    }
  }

  const nameOf = (id: string | null) =>
    clinicians.find((c) => c.user_id === id)?.display_name ?? "Any clinician";

  return (
    <div className="space-y-4">
      <form aria-label="Schedule an appointment" onSubmit={submit} noValidate className="space-y-3">
        {result && <Alert tone={result.tone}>{result.text}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm text-slate-700">
            Clinician
            <select className={FIELD} value={clinicianId} onChange={(e) => setClinicianId(e.target.value)}>
              <option value="">Any clinician</option>
              {clinicians.map((c) => (
                <option key={c.user_id} value={c.user_id}>
                  {c.display_name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm text-slate-700">
            Date and time
            <input
              type="datetime-local"
              className={FIELD}
              value={startLocal}
              onChange={(e) => setStartLocal(e.target.value)}
            />
          </label>
          <label className="text-sm text-slate-700">
            Duration
            <select className={FIELD} value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
              {[15, 30, 45, 60].map((m) => (
                <option key={m} value={m}>
                  {m} minutes
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm text-slate-700">
            Type
            <select
              className={FIELD}
              value={channel}
              onChange={(e) => setChannel(e.target.value as AppointmentChannel)}
            >
              <option value="in_person">In person</option>
              <option value="telehealth">Telehealth</option>
            </select>
          </label>
          {channel === "in_person" && (
            <label className="text-sm text-slate-700">
              Location
              <input className={FIELD} value={location} onChange={(e) => setLocation(e.target.value)} />
            </label>
          )}
          <label className="text-sm text-slate-700">
            Reason (administrative, optional)
            <input
              className={FIELD}
              maxLength={300}
              placeholder="e.g. follow-up visit"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
        </div>
        <Button type="submit" disabled={saving || !patientId}>
          {saving ? "Booking…" : "Book appointment"}
        </Button>
      </form>

      {upcoming && (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-slate-800">Upcoming for this patient</h3>
          {upcoming.length === 0 ? (
            <p className="text-sm text-slate-500">No upcoming appointments.</p>
          ) : (
            <ul aria-label="Upcoming appointments" className="space-y-1 text-sm">
              {upcoming.map((a) => (
                <li key={a.id}>
                  {formatDateTime(a.start_at)} · {a.duration_minutes} min · {nameOf(a.clinician_user_id)} ·{" "}
                  {a.channel === "telehealth" ? "Telehealth" : a.location}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
