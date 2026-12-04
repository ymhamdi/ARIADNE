"use client";

import React, { useState } from "react";
import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { AppShell } from "@/components/layout/AppShell";
import { Alert, Button, Card } from "@/components/ui";
import {
  PatientRoster,
  useDoctorWorkspaceApi,
  type ClinicianShareQrDTO,
  type ProvisionalPatientCreatedDTO,
} from "@/features/doctor-workspace";
import { WaselCareApiError } from "@/lib/api-client/client";
import { useAuth } from "@/lib/auth/auth-context";

export default function DoctorDashboardPage() {
  const api = useDoctorWorkspaceApi();
  const { user } = useAuth();
  const [showAddForm, setShowAddForm] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("en");
  const [bloodType, setBloodType] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<ProvisionalPatientCreatedDTO | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [shareQr, setShareQr] = useState<ClinicianShareQrDTO | null>(null);
  const [qrLoading, setQrLoading] = useState(false);
  const [qrError, setQrError] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);

  async function handleGenerateQr() {
    if (!api.createShareQr) return;
    setQrError(null);
    setCopiedLink(false);
    setQrLoading(true);
    try {
      const qr = await api.createShareQr();
      setShareQr(qr);
    } catch (err) {
      if (err instanceof WaselCareApiError) {
        setQrError(`${err.code}: ${err.message}`);
      } else {
        setQrError("Could not generate share QR code.");
      }
    } finally {
      setQrLoading(false);
    }
  }

  async function handleCopyShareLink(url: string) {
    try {
      await navigator.clipboard.writeText(url);
      setCopiedLink(true);
    } catch {
      setCopiedLink(false);
    }
  }

  async function handleAddPatient(e: React.FormEvent) {
    e.preventDefault();
    if (!user || !api.registerPatient) return;
    setError(null);
    setCreated(null);
    setSubmitting(true);
    try {
      const res = await api.registerPatient({
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        date_of_birth: dateOfBirth || null,
        preferred_language: preferredLanguage,
        blood_type: bloodType.trim() || null,
        initial_clinician_user_id: user.id,
      });
      setCreated(res);
      setFirstName("");
      setLastName("");
      setDateOfBirth("");
      setBloodType("");
      setRefreshKey((k) => k + 1);
    } catch (err) {
      if (err instanceof WaselCareApiError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError("Could not register patient.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell title="Doctor Workspace">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-stone-600">
            Select a patient below to review their longitudinal brief, condition modules, and care plan, or register a
            new provisional patient under your care.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={qrLoading}
              onClick={handleGenerateQr}
            >
              {qrLoading ? "Generating QR..." : shareQr ? "Refresh Share QR" : "Share QR with patient"}
            </Button>
            <Button
              type="button"
              variant={showAddForm ? "secondary" : "primary"}
              size="sm"
              onClick={() => {
                setShowAddForm((v) => !v);
                setError(null);
              }}
            >
              {showAddForm ? "Close form" : "+ Add patient"}
            </Button>
          </div>
        </div>

        {qrError && <Alert tone="danger">{qrError}</Alert>}

        {shareQr && (() => {
          const shareUrl = `${typeof window !== "undefined" ? window.location.origin : ""}${shareQr.share_path}`;
          return (
            <Card
              title="Patient Access Share QR"
              subtitle={`Ask the patient to scan this QR code to grant ${shareQr.clinician_name} (${shareQr.organization_name}) scoped access to their history.`}
            >
              <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
                <div className="shrink-0 self-start rounded-xl border border-stone-200 bg-white p-3">
                  <QRCodeSVG value={shareUrl} size={152} />
                </div>
                <div className="space-y-3 text-sm text-stone-700">
                  <p>
                    The patient chooses which records to share and for how long before confirming. Expires at{" "}
                    <strong>{new Date(shareQr.expires_at).toLocaleTimeString()}</strong>.
                  </p>
                  <div className="rounded-lg border border-stone-200 bg-stone-50 px-3 py-2 font-mono text-xs break-all">
                    {shareUrl}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" size="sm" variant="secondary" onClick={() => handleCopyShareLink(shareUrl)}>
                      {copiedLink ? "Copied link" : "Copy link"}
                    </Button>
                    <Button type="button" size="sm" variant="ghost" onClick={() => setShareQr(null)}>
                      Close
                    </Button>
                  </div>
                </div>
              </div>
            </Card>
          );
        })()}

        {created && (
          <Alert tone="success" title="Provisional patient registered & linked to your care team">
            <div className="mt-1 space-y-1.5 text-sm">
              <p>
                <strong>
                  {created.profile.first_name} {created.profile.last_name}
                </strong>{" "}
                is now on your roster.
              </p>
              {created.claim_code && (
                <div className="mt-2 flex flex-wrap items-center gap-4">
                  <div className="rounded-lg border border-emerald-200 bg-white p-2">
                    <QRCodeSVG
                      value={`${typeof window !== "undefined" ? window.location.origin : ""}/patient/claim?code=${encodeURIComponent(created.claim_code)}`}
                      size={104}
                    />
                  </div>
                  <p>
                    One-time patient claim code:{" "}
                    <code className="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-emerald-900">
                      {created.claim_code}
                    </code>{" "}
                    (patient can scan this QR code or enter the code at{" "}
                    <code className="font-mono text-xs">/patient/claim</code>).
                  </p>
                </div>
              )}
              <div className="pt-1">
                <Link
                  href={`/doctor/patients/${encodeURIComponent(created.patient.id)}`}
                  className="font-semibold text-teal-800 underline"
                >
                  Open patient chart →
                </Link>
              </div>
            </div>
          </Alert>
        )}

        {showAddForm && (
          <Card
            title="Register Provisional Patient"
            subtitle="Creates a provisional patient chart in your organization and links them to you as primary clinician."
          >
            {error && (
              <Alert tone="danger" className="mb-4">
                {error}
              </Alert>
            )}
            <form onSubmit={handleAddPatient} className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700" htmlFor="p-first">
                  First name *
                </label>
                <input
                  id="p-first"
                  type="text"
                  required
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  placeholder="Yasmine"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700" htmlFor="p-last">
                  Last name *
                </label>
                <input
                  id="p-last"
                  type="text"
                  required
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  placeholder="Trabelsi"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700" htmlFor="p-dob">
                  Date of birth
                </label>
                <input
                  id="p-dob"
                  type="date"
                  value={dateOfBirth}
                  onChange={(e) => setDateOfBirth(e.target.value)}
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700" htmlFor="p-lang">
                  Preferred language
                </label>
                <select
                  id="p-lang"
                  value={preferredLanguage}
                  onChange={(e) => setPreferredLanguage(e.target.value)}
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                >
                  <option value="en">English (en)</option>
                  <option value="fr">French (fr)</option>
                  <option value="ar">Arabic (ar)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-stone-700" htmlFor="p-blood">
                  Blood type (optional)
                </label>
                <input
                  id="p-blood"
                  type="text"
                  value={bloodType}
                  onChange={(e) => setBloodType(e.target.value)}
                  className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm focus:border-teal-700 focus:outline-none"
                  placeholder="O+"
                />
              </div>
              <div className="flex items-end sm:justify-end">
                <Button type="submit" disabled={submitting || !user}>
                  {submitting ? "Registering..." : "Create & Link Patient"}
                </Button>
              </div>
            </form>
          </Card>
        )}

        <PatientRoster api={api} refreshKey={refreshKey} />
      </div>
    </AppShell>
  );
}
