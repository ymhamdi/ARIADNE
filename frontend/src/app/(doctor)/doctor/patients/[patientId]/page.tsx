"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import {
  DoctorPatientWorkspace,
  useClinicianCoordinationApi,
  useDoctorWorkspaceApi,
} from "@/features/doctor-workspace";

export default function DoctorPatientPage() {
  const { patientId } = useParams<{ patientId: string }>();
  const api = useDoctorWorkspaceApi();
  const coordinationApi = useClinicianCoordinationApi();

  return (
    <AppShell title="Patient">
      <Link href="/doctor/dashboard" className="mb-4 inline-block text-sm text-brand-700 hover:underline">
        ← My patients
      </Link>
      <DoctorPatientWorkspace patientId={patientId} api={api} coordinationApi={coordinationApi} />
    </AppShell>
  );
}
