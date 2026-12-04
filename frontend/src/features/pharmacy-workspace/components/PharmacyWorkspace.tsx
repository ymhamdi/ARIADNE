"use client";

import React, { useState } from "react";
import { Alert, Badge, Button, Card } from "@/components/ui";
import type { PharmacyApi } from "@/features/pharmacy-workspace/api";
import { DispenseHistory } from "@/features/pharmacy-workspace/components/DispenseHistory";
import { DispensePanel } from "@/features/pharmacy-workspace/components/DispensePanel";
import { PrescriptionLookup } from "@/features/pharmacy-workspace/components/PrescriptionLookup";
import { ReviewFlagForm } from "@/features/pharmacy-workspace/components/ReviewFlagForm";
import { applyDispense } from "@/features/pharmacy-workspace/dispense";
import { IntegrityLog } from "@/features/trust-ledger/components/IntegrityLog";
import type { PharmacyPrescriptionDTO, PrescriptionStatus } from "@/features/pharmacy-workspace/types";

const STATUS: Record<PrescriptionStatus, { label: string; tone: "success" | "info" | "neutral" | "danger" }> = {
  draft: { label: "Not signed", tone: "danger" },
  signed: { label: "Ready to dispense", tone: "info" },
  partially_dispensed: { label: "Partially dispensed", tone: "info" },
  dispensed: { label: "Fully dispensed", tone: "success" },
  cancelled: { label: "Cancelled", tone: "danger" },
  expired: { label: "Expired", tone: "danger" },
};

/**
 * The verification code is needed again for every dispense. It lives in this component's memory only:
 * never in storage, the URL or a log, and it is gone as soon as another prescription is verified.
 */
interface VerifiedPrescription {
  prescription: PharmacyPrescriptionDTO;
  code: string;
}

function subtitle(rx: PharmacyPrescriptionDTO): string {
  return [
    rx.prescriber_name ?? "Prescriber not named",
    rx.organization_name,
    rx.valid_until ? `valid until ${new Date(rx.valid_until).toLocaleDateString("en-GB")}` : "no end date",
  ]
    .filter(Boolean)
    .join(" · ");
}

export interface PharmacyWorkspaceProps {
  api: PharmacyApi;
  now?: () => Date;
}

export function PharmacyWorkspace({ api, now }: PharmacyWorkspaceProps) {
  const [verified, setVerified] = useState<VerifiedPrescription | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);

  /** Updates the prescription only if it is still the one on screen when the answer arrives. */
  function update(id: string, change: (rx: PharmacyPrescriptionDTO) => PharmacyPrescriptionDTO) {
    setVerified((current) =>
      current?.prescription.prescription_id === id
        ? { ...current, prescription: change(current.prescription) }
        : current,
    );
  }

  async function reload({ prescription, code }: VerifiedPrescription): Promise<boolean> {
    const id = prescription.prescription_id;
    try {
      const fresh = await api.verifyPrescription({ prescription_id: id, verification_code: code });
      update(id, () => fresh);
      setHistoryRefresh((n) => n + 1);
      return true;
    } catch {
      return false;
    }
  }

  return (
    <div className="space-y-4">
      <Alert tone="info" title="Prescription view only">
        You see the prescribed lines and what remains to dispense. Patient history, diagnoses and
        documents are not available in the pharmacy workspace.
      </Alert>

      {!verified ? (
        <Card
          title="Verify a prescription"
          subtitle="Ask the patient for the prescription number and the verification code."
          action={api.isMock ? <Badge tone="warning">Synthetic demo data</Badge> : undefined}
        >
          <PrescriptionLookup
            api={api}
            onVerified={(prescription, code) => setVerified({ prescription, code })}
          />
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card
            className="lg:col-span-2"
            title={
              verified.prescription.patient_initials
                ? `Prescription for ${verified.prescription.patient_initials}`
                : "Prescription"
            }
            subtitle={subtitle(verified.prescription)}
            action={
              <Badge tone={STATUS[verified.prescription.status].tone}>
                {STATUS[verified.prescription.status].label}
              </Badge>
            }
          >
            {verified.prescription.severe_drug_allergy_warnings.length > 0 && (
              <Alert tone="warning" title="Recorded severe allergy" className="mb-3">
                {verified.prescription.severe_drug_allergy_warnings.join(", ")}. Check before dispensing.
              </Alert>
            )}
            <DispensePanel
              api={api}
              prescription={verified.prescription}
              verificationCode={verified.code}
              now={now}
              onDispensed={(event) => {
                update(verified.prescription.prescription_id, (rx) => applyDispense(rx, event));
                setHistoryRefresh((n) => n + 1);
              }}
              onOutdated={() => reload(verified)}
            />
            <Button className="mt-4" variant="ghost" size="sm" onClick={() => setVerified(null)}>
              Verify another prescription
            </Button>
          </Card>
          <Card title="Ask the prescriber">
            <ReviewFlagForm api={api} prescriptionId={verified.prescription.prescription_id} />
          </Card>
        </div>
      )}

      <DispenseHistory api={api} refreshKey={historyRefresh} />
      <IntegrityLog />
    </div>
  );
}
