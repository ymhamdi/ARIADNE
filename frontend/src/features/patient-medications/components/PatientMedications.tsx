"use client";

import React from "react";
import { ChevronDown, Info, Pill, ReceiptText } from "lucide-react";
import { Alert, Button } from "@/components/ui";
import {
  DataSourceTag,
  DISPLAY,
  EmptyState,
  FOCUS,
  LoadingBlock,
  PageHeader,
  describeApiError,
} from "@/features/patient-dashboard";
import type { MedicationsApi } from "@/features/patient-medications/api";
import { isCurrentMedication, isCurrentPrescription } from "@/features/patient-medications/format";
import { useMedications } from "@/features/patient-medications/hooks";
import { AddMedicationForm } from "@/features/patient-medications/components/AddMedicationForm";
import { MedicationItem } from "@/features/patient-medications/components/MedicationItem";
import { PrescriptionCard } from "@/features/patient-medications/components/PrescriptionCard";

export interface PatientMedicationsProps {
  patientId: string;
  api: MedicationsApi;
}

const SECTION_HEADING = `${DISPLAY} text-xl font-medium leading-tight text-stone-900`;
const SUMMARY = `flex cursor-pointer list-none items-center gap-2 rounded-md text-sm font-medium text-stone-600 hover:text-stone-900 [&::-webkit-details-marker]:hidden ${FOCUS}`;

export function PatientMedications({ patientId, api }: PatientMedicationsProps) {
  const { medications, prescriptions, retryMedications, retryPrescriptions, add } = useMedications(api, patientId);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Medications"
        title="Your medicines"
        description="What you take, where each entry came from, and how much of each prescription the pharmacy has handed over."
        aside={api.isMock ? <DataSourceTag /> : undefined}
      />

      <div className="flex gap-3 rounded-xl bg-stone-100/80 px-4 py-3.5 text-[13px] leading-relaxed text-stone-600">
        <Info aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-stone-500" strokeWidth={1.75} />
        <p>
          This list is for keeping track. Do not start, stop or change a medicine or its dose without
          talking to your doctor or pharmacist.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
        <div className="space-y-8 lg:col-span-7">
          <section aria-labelledby="current-meds-heading" className="space-y-4">
            <h2 id="current-meds-heading" className={`${SECTION_HEADING} border-b border-stone-200/80 pb-3`}>
              Currently taking
              {medications.status === "ready" && ` (${medications.items.filter(isCurrentMedication).length})`}
            </h2>

            {medications.status === "loading" && <LoadingBlock label="Loading your medicines…" rows={3} />}
            {medications.status === "error" && <ErrorBlock error={medications.error} onRetry={retryMedications} />}

            {medications.status === "ready" && (() => {
              const current = medications.items.filter(isCurrentMedication);
              const past = medications.items.filter((m) => !isCurrentMedication(m));
              return (
                <>
                  {current.length === 0 ? (
                    <EmptyState icon={<Pill />} title="No current medicines are recorded.">
                      Medicines from your prescriptions and the ones you add appear here.
                    </EmptyState>
                  ) : (
                    <ul aria-label="Current medicines" className="space-y-3">
                      {current.map((m) => (
                        <li key={m.id}>
                          <MedicationItem medication={m} />
                        </li>
                      ))}
                    </ul>
                  )}
                  {past.length > 0 && (
                    <details className="group">
                      <summary className={SUMMARY}>
                        Past medicines ({past.length})
                        <ChevronDown aria-hidden="true" className="h-4 w-4 text-stone-400 transition-transform group-open:rotate-180" />
                      </summary>
                      <ul aria-label="Past medicines" className="mt-3 space-y-3">
                        {past.map((m) => (
                          <li key={m.id}>
                            <MedicationItem medication={m} />
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </>
              );
            })()}
          </section>

          {medications.status === "ready" && <AddMedicationForm onAdd={add} />}
        </div>

        <section aria-labelledby="prescriptions-heading" className="space-y-4 lg:col-span-5">
          <h2 id="prescriptions-heading" className={`${SECTION_HEADING} border-b border-stone-200/80 pb-3`}>
            Prescriptions
          </h2>

          {prescriptions.status === "loading" && <LoadingBlock label="Loading your prescriptions…" rows={2} />}
          {prescriptions.status === "error" && <ErrorBlock error={prescriptions.error} onRetry={retryPrescriptions} />}

          {prescriptions.status === "ready" && (() => {
            const sorted = [...prescriptions.items].sort((a, b) => b.issued_at.localeCompare(a.issued_at));
            const current = sorted.filter(isCurrentPrescription);
            const past = sorted.filter((p) => !isCurrentPrescription(p));
            if (sorted.length === 0) {
              return (
                <EmptyState icon={<ReceiptText />} title="You have no prescriptions yet.">
                  Prescriptions signed by your clinicians will appear here.
                </EmptyState>
              );
            }
            return (
              <>
                {current.length === 0 ? (
                  <p className="text-sm text-stone-600">No prescription is waiting to be collected.</p>
                ) : (
                  <ul aria-label="Current prescriptions" className="space-y-3">
                    {current.map((p) => (
                      <li key={p.id}>
                        <PrescriptionCard prescription={p} />
                      </li>
                    ))}
                  </ul>
                )}
                {past.length > 0 && (
                  <details className="group">
                    <summary className={SUMMARY}>
                      Past prescriptions ({past.length})
                      <ChevronDown aria-hidden="true" className="h-4 w-4 text-stone-400 transition-transform group-open:rotate-180" />
                    </summary>
                    <ul aria-label="Past prescriptions" className="mt-3 space-y-3">
                      {past.map((p) => (
                        <li key={p.id}>
                          <PrescriptionCard prescription={p} />
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </>
            );
          })()}
        </section>
      </div>
    </div>
  );
}

function ErrorBlock({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const view = describeApiError(error);
  return (
    <Alert tone={view.tone} title={view.title}>
      <p>{view.message}</p>
      <Button variant="secondary" size="sm" className="mt-3" onClick={onRetry}>
        Try again
      </Button>
    </Alert>
  );
}
