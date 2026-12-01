import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type {
  AppointmentCreate,
  AppointmentFilters,
  AppointmentOut,
  AppointmentUpdate,
  CarePlanCreate,
  CarePlanOut,
  CarePlanUpdate,
  ConsultationCreate,
  ConsultationOut,
  ConsultationUpdate,
  ReminderCreate,
  ReminderFilters,
  ReminderOut,
  ReminderUpdate,
  TimelineEvent,
} from '@/types/api';

import { cleanParams, http } from '../http';
import type { QueryHookOptions } from './common';
import { documentKeys } from './documents';

/**
 * Care continuity (patient side): consultations, care plans, appointments, reminders, timeline.
 * WASSEL CARE never books a real appointment: appointments are the patient's own records
 * (`kind=patient_recorded`) or demo data (`simulated_demo`) — the UI must say so.
 */
export const careKeys = {
  all: ['care'] as const,
  consultations: () => [...careKeys.all, 'consultations'] as const,
  consultation: (id: number) => [...careKeys.consultations(), id] as const,
  carePlans: () => [...careKeys.all, 'care-plans'] as const,
  appointments: (filters: AppointmentFilters = {}) =>
    [...careKeys.all, 'appointments', filters] as const,
  reminders: (filters: ReminderFilters = {}) => [...careKeys.all, 'reminders', filters] as const,
  timeline: () => [...careKeys.all, 'timeline'] as const,
};

/* Consultations ------------------------------------------------------------------------------- */

export async function listConsultations(): Promise<ConsultationOut[]> {
  const { data } = await http.get<ConsultationOut[]>('/consultations');
  return data;
}

export async function createConsultation(input: ConsultationCreate): Promise<ConsultationOut> {
  const { data } = await http.post<ConsultationOut>('/consultations', input);
  return data;
}

export async function getConsultation(consultationId: number): Promise<ConsultationOut> {
  const { data } = await http.get<ConsultationOut>(`/consultations/${consultationId}`);
  return data;
}

export async function updateConsultation(
  consultationId: number,
  input: ConsultationUpdate,
): Promise<ConsultationOut> {
  const { data } = await http.patch<ConsultationOut>(`/consultations/${consultationId}`, input);
  return data;
}

export async function deleteConsultation(consultationId: number): Promise<void> {
  await http.delete(`/consultations/${consultationId}`);
}

/* Care plans ---------------------------------------------------------------------------------- */

export async function listCarePlans(): Promise<CarePlanOut[]> {
  const { data } = await http.get<CarePlanOut[]>('/care-plans');
  return data;
}

export async function createCarePlan(input: CarePlanCreate): Promise<CarePlanOut> {
  const { data } = await http.post<CarePlanOut>('/care-plans', input);
  return data;
}

/** Patients may change only `status` of clinician-authored items (403 `clinician_item_readonly`). */
export async function updateCarePlan(
  carePlanId: number,
  input: CarePlanUpdate,
): Promise<CarePlanOut> {
  const { data } = await http.patch<CarePlanOut>(`/care-plans/${carePlanId}`, input);
  return data;
}

/** Patients may delete only their own items (403 `clinician_item_readonly`). */
export async function deleteCarePlan(carePlanId: number): Promise<void> {
  await http.delete(`/care-plans/${carePlanId}`);
}

/* Appointments -------------------------------------------------------------------------------- */

export async function listAppointments(
  filters: AppointmentFilters = {},
): Promise<AppointmentOut[]> {
  const { data } = await http.get<AppointmentOut[]>('/appointments', {
    params: cleanParams(filters),
  });
  return data;
}

export async function createAppointment(input: AppointmentCreate): Promise<AppointmentOut> {
  const { data } = await http.post<AppointmentOut>('/appointments', input);
  return data;
}

export async function updateAppointment(
  appointmentId: number,
  input: AppointmentUpdate,
): Promise<AppointmentOut> {
  const { data } = await http.patch<AppointmentOut>(`/appointments/${appointmentId}`, input);
  return data;
}

export async function deleteAppointment(appointmentId: number): Promise<void> {
  await http.delete(`/appointments/${appointmentId}`);
}

/* Reminders ----------------------------------------------------------------------------------- */

export async function listReminders(filters: ReminderFilters = {}): Promise<ReminderOut[]> {
  const { data } = await http.get<ReminderOut[]>('/reminders', { params: cleanParams(filters) });
  return data;
}

export async function createReminder(input: ReminderCreate): Promise<ReminderOut> {
  const { data } = await http.post<ReminderOut>('/reminders', input);
  return data;
}

export async function updateReminder(
  reminderId: number,
  input: ReminderUpdate,
): Promise<ReminderOut> {
  const { data } = await http.patch<ReminderOut>(`/reminders/${reminderId}`, input);
  return data;
}

export async function deleteReminder(reminderId: number): Promise<void> {
  await http.delete(`/reminders/${reminderId}`);
}

/* Timeline ------------------------------------------------------------------------------------ */

/** Ascending by date. */
export async function getTimeline(): Promise<TimelineEvent[]> {
  const { data } = await http.get<TimelineEvent[]>('/care/timeline');
  return data;
}

/* Hooks --------------------------------------------------------------------------------------- */

export function useConsultations(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: careKeys.consultations(), queryFn: listConsultations, ...options });
}

export function useConsultation(
  consultationId: number | undefined,
  options: QueryHookOptions = {},
) {
  return useQuery({
    queryKey: careKeys.consultation(consultationId ?? 0),
    queryFn: () => getConsultation(consultationId ?? 0),
    ...options,
    enabled: consultationId !== undefined && (options.enabled ?? true),
  });
}

export function useCarePlans(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: careKeys.carePlans(), queryFn: listCarePlans, ...options });
}

export function useAppointments(filters: AppointmentFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: careKeys.appointments(filters),
    queryFn: () => listAppointments(filters),
    ...options,
  });
}

export function useReminders(filters: ReminderFilters = {}, options: QueryHookOptions = {}) {
  return useQuery({
    queryKey: careKeys.reminders(filters),
    queryFn: () => listReminders(filters),
    ...options,
  });
}

export function useTimeline(options: QueryHookOptions = {}) {
  return useQuery({ queryKey: careKeys.timeline(), queryFn: getTimeline, ...options });
}

/** Care items are linked to each other (reminders → appointments → care plans): refresh all. */
function useInvalidateCare() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: careKeys.all });
  };
}

export function useCreateConsultation() {
  const invalidate = useInvalidateCare();
  return useMutation({ mutationFn: createConsultation, onSuccess: invalidate });
}

export function useUpdateConsultation() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: ConsultationUpdate }) =>
      updateConsultation(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteConsultation() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: (consultationId: number) => deleteConsultation(consultationId),
    onSuccess: () => {
      invalidate();
      // Documents may reference the consultation (`consultation_id`).
      void queryClient.invalidateQueries({ queryKey: documentKeys.all });
    },
  });
}

export function useCreateCarePlan() {
  const invalidate = useInvalidateCare();
  return useMutation({ mutationFn: createCarePlan, onSuccess: invalidate });
}

export function useUpdateCarePlan() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: CarePlanUpdate }) => updateCarePlan(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteCarePlan() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: (carePlanId: number) => deleteCarePlan(carePlanId),
    onSuccess: invalidate,
  });
}

export function useCreateAppointment() {
  const invalidate = useInvalidateCare();
  return useMutation({ mutationFn: createAppointment, onSuccess: invalidate });
}

export function useUpdateAppointment() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: AppointmentUpdate }) =>
      updateAppointment(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteAppointment() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: (appointmentId: number) => deleteAppointment(appointmentId),
    onSuccess: invalidate,
  });
}

export function useCreateReminder() {
  const invalidate = useInvalidateCare();
  return useMutation({ mutationFn: createReminder, onSuccess: invalidate });
}

export function useUpdateReminder() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: ReminderUpdate }) => updateReminder(id, input),
    onSuccess: invalidate,
  });
}

export function useDeleteReminder() {
  const invalidate = useInvalidateCare();
  return useMutation({
    mutationFn: (reminderId: number) => deleteReminder(reminderId),
    onSuccess: invalidate,
  });
}
