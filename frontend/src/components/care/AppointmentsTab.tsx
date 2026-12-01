import { zodResolver } from '@hookform/resolvers/zod';
import { CalendarClock, Info, Pencil, Plus, Trash } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Badge,
  Button,
  ConfirmDialog,
  DateText,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  Modal,
  Select,
  Textarea,
  useToast,
} from '@/components/ui';
import {
  useAppointments,
  useCreateAppointment,
  useDeleteAppointment,
  useUpdateAppointment,
} from '@/services/api/care';
import { useSpecialties } from '@/services/api/directory';
import { APPOINTMENT_STATUSES, type AppointmentOut, type AppointmentStatus } from '@/types/api';

import { isPast, orNull, toDateTimeInput } from './careUtils';
import { OriginBadge } from './OriginBadge';
import { StatusSelect } from './StatusSelect';
import { useSpecialtyName } from './useSpecialtyName';

const schema = z.object({
  scheduled_at: z.string().min(1, 'validation.dateRequired'),
  provider_name: z.string().trim().max(200, 'validation.max200'),
  specialty_code: z.string(),
  notes: z.string(),
  status: z.enum(APPOINTMENT_STATUSES),
});
type Values = z.infer<typeof schema>;
const FIELDS = ['scheduled_at', 'provider_name', 'specialty_code', 'notes', 'status'] as const;

function AppointmentForm({
  appointment,
  onClose,
}: {
  appointment: AppointmentOut | null;
  onClose: () => void;
}) {
  const { t } = useTranslation('care');
  const toast = useToast();
  const specialties = useSpecialties({ staleTime: 60 * 60 * 1000 });
  const create = useCreateAppointment();
  const update = useUpdateAppointment();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      scheduled_at: toDateTimeInput(appointment?.scheduled_at),
      provider_name: appointment?.provider_name ?? '',
      specialty_code: appointment?.specialty_code ?? '',
      notes: appointment?.notes ?? '',
      status: appointment?.status ?? 'planned',
    },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const input = {
      scheduled_at: values.scheduled_at,
      provider_name: orNull(values.provider_name),
      specialty_code: orNull(values.specialty_code),
      notes: orNull(values.notes),
      status: values.status,
    };
    const handlers = {
      onSuccess: () => {
        toast.success(t(appointment ? 'appointments.updated' : 'appointments.created'));
        onClose();
      },
      onError: (error: Error) => {
        if (!applyApiFieldErrors(error, setError, FIELDS)) setFormError(error.message);
      },
    };
    if (appointment) update.mutate({ id: appointment.id, input }, handlers);
    else create.mutate(input, handlers);
  });

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t(appointment ? 'appointments.editTitle' : 'appointments.createTitle')}
      description={t('appointments.notice')}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" loading={create.isPending || update.isPending}>
            {t('common:actions.save')}
          </Button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        {formError ? (
          <Alert variant="danger" live className="sm:col-span-2">
            {formError}
          </Alert>
        ) : null}
        <FormField
          label={t('fields.scheduled_at')}
          required
          error={fe(errors.scheduled_at?.message)}
        >
          <Input type="datetime-local" {...register('scheduled_at')} />
        </FormField>
        <FormField label={t('fields.status')} required>
          <Select
            {...register('status')}
            options={APPOINTMENT_STATUSES.map((s) => ({
              value: s,
              label: t(`common:enum.AppointmentStatus.${s}`),
            }))}
          />
        </FormField>
        <FormField
          label={t('fields.provider_name')}
          optional
          hint={t('appointments.providerHint')}
          error={fe(errors.provider_name?.message)}
        >
          <Input autoComplete="off" {...register('provider_name')} />
        </FormField>
        <FormField label={t('fields.specialty_code')} optional>
          <Select
            placeholder={t('fields.noSpecialty')}
            {...register('specialty_code')}
            options={(specialties.data ?? []).map((s) => ({ value: s.code, label: s.name_fr }))}
          />
        </FormField>
        <FormField label={t('fields.notes')} optional className="sm:col-span-2">
          <Textarea rows={3} {...register('notes')} />
        </FormField>
      </div>
    </Modal>
  );
}

/** The patient's own appointment notes. WASSEL CARE never books an appointment. */
export function AppointmentsTab() {
  const { t } = useTranslation('care');
  const toast = useToast();
  const appointments = useAppointments();
  const update = useUpdateAppointment();
  const remove = useDeleteAppointment();
  const specialtyName = useSpecialtyName();
  const [editing, setEditing] = useState<AppointmentOut | 'new' | null>(null);
  const [deleting, setDeleting] = useState<AppointmentOut | null>(null);

  const { upcoming, past } = useMemo(() => {
    const all = [...(appointments.data ?? [])].sort((a, b) =>
      a.scheduled_at.localeCompare(b.scheduled_at),
    );
    return {
      upcoming: all.filter((a) => !isPast(a.scheduled_at)),
      past: all.filter((a) => isPast(a.scheduled_at)).reverse(),
    };
  }, [appointments.data]);

  const changeStatus = (item: AppointmentOut, status: AppointmentStatus) =>
    update.mutate(
      { id: item.id, input: { status } },
      {
        onSuccess: () => toast.success(t('statusUpdated')),
        onError: (error) => toast.error(t('errors.statusFailed'), error.message),
      },
    );

  const renderList = (items: AppointmentOut[], titleKey: string, emptyKey: string) => (
    <section aria-label={t(titleKey)} className="flex flex-col gap-3">
      <h3 className="text-lg font-semibold text-ink-900">
        {t(titleKey)} <span className="text-sm font-normal text-ink-600">({items.length})</span>
      </h3>
      {items.length === 0 ? (
        <p className="text-sm text-ink-600">{t(emptyKey)}</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {items.map((item) => (
            <li
              key={item.id}
              className="rounded-xl border border-ink-200 bg-white p-4 shadow-card sm:p-5"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold text-brand-800">
                    <DateText value={item.scheduled_at} format="datetime" />
                  </p>
                  <h4 className="text-lg font-semibold text-ink-900">
                    {item.provider_name ?? item.center_name ?? t('appointments.noProvider')}
                  </h4>
                  <p className="text-sm text-ink-600">
                    {[
                      specialtyName(item.specialty_code),
                      item.provider_name ? item.center_name : null,
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <OriginBadge
                    origin={item.kind === 'simulated_demo' ? 'simulated' : 'patient'}
                    mine
                  />
                  <Badge
                    tone={
                      item.status === 'cancelled' || item.status === 'missed' ? 'neutral' : 'brand'
                    }
                  >
                    {t(`common:enum.AppointmentStatus.${item.status}`)}
                  </Badge>
                </div>
              </div>
              {item.notes ? (
                <p className="mt-2 whitespace-pre-line text-sm text-ink-800">{item.notes}</p>
              ) : null}
              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-ink-100 pt-3">
                <StatusSelect
                  enumName="AppointmentStatus"
                  values={APPOINTMENT_STATUSES}
                  value={item.status}
                  disabled={update.isPending}
                  onChange={(status) => changeStatus(item, status)}
                />
                <div className="ms-auto flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={Pencil}
                    onClick={() => setEditing(item)}
                  >
                    {t('common:actions.edit')}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    leftIcon={Trash}
                    onClick={() => setDeleting(item)}
                  >
                    {t('common:actions.delete')}
                  </Button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );

  return (
    <div className="flex flex-col gap-5">
      <Alert variant="info" icon={Info} title={t('appointments.noticeTitle')}>
        {t('appointments.notice')}
      </Alert>
      <div className="flex justify-end">
        <Button leftIcon={Plus} onClick={() => setEditing('new')}>
          {t('appointments.add')}
        </Button>
      </div>
      {appointments.isPending ? (
        <LoadingState />
      ) : appointments.isError ? (
        <ErrorState
          error={appointments.error}
          onRetry={() => void appointments.refetch()}
          retrying={appointments.isFetching}
        />
      ) : upcoming.length + past.length === 0 ? (
        <EmptyState
          icon={CalendarClock}
          title={t('appointments.empty')}
          description={t('appointments.emptyHint')}
        />
      ) : (
        <>
          {renderList(upcoming, 'appointments.upcoming', 'appointments.noUpcoming')}
          {renderList(past, 'appointments.past', 'appointments.noPast')}
        </>
      )}
      {editing ? (
        <AppointmentForm
          appointment={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      ) : null}
      <ConfirmDialog
        open={deleting !== null}
        title={t('appointments.deleteTitle')}
        description={t('appointments.deleteDescription')}
        confirmLabel={t('common:actions.delete')}
        loading={remove.isPending}
        onCancel={() => setDeleting(null)}
        onConfirm={() => {
          if (!deleting) return;
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success(t('appointments.deleted'));
              setDeleting(null);
            },
            onError: (error) => {
              toast.error(t('errors.deleteFailed'), error.message);
              setDeleting(null);
            },
          });
        }}
      />
    </div>
  );
}
