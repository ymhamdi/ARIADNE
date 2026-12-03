"use client";

import React, { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { DISPLAY, FOCUS, SURFACE, describeApiError, formatDateOnly } from "@/features/patient-dashboard";
import {
  buildScope,
  CAREGIVER_PERMISSION_OPTIONS,
  type CaregiverPermissionId,
} from "@/features/caregiver-access/permissions";
import type {
  CaregiverInvitationCreate,
  CaregiverInvitationCreatedDTO,
} from "@/features/caregiver-access/types";

const DURATIONS = [
  { days: 7, label: "1 week" },
  { days: 30, label: "1 month" },
  { days: 90, label: "3 months" },
] as const;

const INPUT = `w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-brand-600 ${FOCUS}`;

/** End of the chosen period, as an ISO timestamp. Every invitation has an end date. */
export function validUntil(days: number, now: Date = new Date()): string {
  return new Date(now.getTime() + days * 24 * 60 * 60 * 1000).toISOString();
}

export interface InviteCaregiverFormProps {
  onInvite: (body: CaregiverInvitationCreate) => Promise<CaregiverInvitationCreatedDTO>;
  now?: () => Date;
}

export function InviteCaregiverForm({ onInvite, now = () => new Date() }: InviteCaregiverFormProps) {
  const [contact, setContact] = useState("");
  const [selected, setSelected] = useState<CaregiverPermissionId[]>([]);
  const [days, setDays] = useState<number>(30);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);
  /** Holds the one-time code. It lives only in this page and is never stored or logged. */
  const [created, setCreated] = useState<CaregiverInvitationCreatedDTO | null>(null);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");

  function toggle(id: CaregiverPermissionId) {
    setSelected((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));
  }

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopyState("copied");
    } catch {
      setCopyState("failed");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setCreated(null);
    setCopyState("idle");
    if (!contact.trim()) {
      setError({ title: "Check your entries", message: "Enter their email address or phone number." });
      return;
    }
    if (selected.length === 0) {
      setError({ title: "Check your entries", message: "Choose at least one thing they can see or do." });
      return;
    }
    const scope = buildScope(selected);
    setBusy(true);
    try {
      const result = await onInvite({
        invited_contact: contact.trim(),
        requested_actions: scope.actions,
        requested_categories: scope.categories,
        valid_until: validUntil(days, now()),
      });
      setCreated(result);
      setContact("");
      setSelected([]);
    } catch (err) {
      const view = describeApiError(err);
      setError({ title: view.title, message: view.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="invite-heading" className={`${SURFACE} p-5 sm:p-6`}>
      <h2 id="invite-heading" className={`${DISPLAY} text-xl font-medium leading-tight text-stone-900`}>
        Invite someone to help
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-stone-500">
        They sign in with their own account and see only what you choose here. Your medical
        history, documents and medicines stay private.
      </p>

      {created && (
        <Alert tone="success" title="Invitation created" className="mt-4">
          <p>
            Give this code to {created.invitation.invited_contact} yourself. ARIADNE does not send it.
            They enter it in their own caregiver account, and access starts only then.
          </p>
          <p className="mt-3">
            <code
              aria-label="Invitation code"
              className="block select-all break-all rounded-md border border-stone-300 bg-white px-3 py-2 font-mono text-sm text-stone-900"
            >
              {created.invitation_token}
            </code>
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button type="button" variant="secondary" size="sm" onClick={() => copyCode(created.invitation_token)}>
              {copyState === "copied" ? "Copied" : "Copy code"}
            </Button>
            <span role="status" className="text-xs">
              {copyState === "failed" && "Could not copy. Select the code and copy it yourself."}
            </span>
          </div>
          <p className="mt-3 text-xs">
            Shown only once. It works one time, until {formatDateOnly(created.invitation.expires_at)}. Share it
            only with the person you are inviting.
          </p>
        </Alert>
      )}
      {error && (
        <Alert tone="warning" title={error.title} className="mt-4">
          {error.message}
        </Alert>
      )}

      <form aria-label="Invite a caregiver" onSubmit={handleSubmit} className="mt-5 space-y-5">
        <div>
          <label htmlFor="cg-contact" className="mb-1.5 block text-sm font-medium text-stone-700">
            Their email or phone number
          </label>
          <input
            id="cg-contact"
            type="text"
            autoComplete="off"
            maxLength={200}
            value={contact}
            onChange={(e) => setContact(e.target.value)}
            placeholder="name@example.org"
            className={INPUT}
          />
        </div>

        <fieldset>
          <legend className="mb-2 text-sm font-medium text-stone-700">What they can see and do</legend>
          <div className="space-y-2">
            {CAREGIVER_PERMISSION_OPTIONS.map((option) => {
              const id = `cg-perm-${option.id}`;
              const checked = selected.includes(option.id);
              return (
                <label
                  key={option.id}
                  htmlFor={id}
                  className={`flex cursor-pointer gap-3 rounded-lg border px-3.5 py-3 transition-colors focus-within:ring-2 focus-within:ring-brand-500/60 ${
                    checked ? "border-brand-500/60 bg-brand-50/50" : "border-stone-200 bg-white hover:border-stone-300"
                  }`}
                >
                  <input
                    id={id}
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggle(option.id)}
                    className="mt-0.5 h-4 w-4 shrink-0 accent-brand-600"
                  />
                  <span>
                    <span className="block text-sm font-medium text-stone-900">{option.label}</span>
                    <span className="block text-xs leading-relaxed text-stone-500">{option.description}</span>
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>

        <fieldset>
          <legend className="mb-2 text-sm font-medium text-stone-700">Access ends after</legend>
          <div className="flex flex-wrap gap-2">
            {DURATIONS.map((d) => {
              const id = `cg-days-${d.days}`;
              return (
                <label
                  key={d.days}
                  htmlFor={id}
                  className={`cursor-pointer rounded-lg border px-3.5 py-2 text-sm focus-within:ring-2 focus-within:ring-brand-500/60 ${
                    days === d.days ? "border-brand-500/60 bg-brand-50/50 font-medium text-stone-900" : "border-stone-200 bg-white text-stone-600"
                  }`}
                >
                  <input
                    id={id}
                    type="radio"
                    name="cg-duration"
                    className="sr-only"
                    checked={days === d.days}
                    onChange={() => setDays(d.days)}
                  />
                  {d.label}
                </label>
              );
            })}
          </div>
        </fieldset>

        <Button type="submit" disabled={busy} className="w-full sm:w-auto">
          {busy ? "Creating…" : "Create invitation"}
        </Button>
      </form>
    </section>
  );
}
