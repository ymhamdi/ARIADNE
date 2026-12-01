import { zodResolver } from '@hookform/resolvers/zod';
import { Pencil, Plus, Stethoscope, Trash } from 'lucide-react';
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
  SyntheticDataBadge,
  Textarea,
  useToast,
} from '@/components/ui';
import {
  useConsultations,
  useCreateConsultation,
  useDeleteConsultation,
  useUpdateConsultation,
} from '@/services/api/care';
import { useSpecialties } from '@/services/api/directory';
import { CONSULTATION_STATUSES, type ConsultationOut } from '@/types/api';

import { doctorName, orNull, toDateTimeInput } from './careUtils';
import { OriginBadge } from './OriginBadge';
import { StatusSelect } from './StatusSelect';
import { useSpecialtyName } from './useSpecialtyName';

const schema = z.object({
  consulted_at: z.string().min(1, 'validation.dateRequired'),
  provider_name: z.string().trim().max(200, 'validation.max200'),
  specialty_code: z.string(),
  reason: z.string(),
  notes: z.string(),
  outcome_summary: z.string(),
  status: z.enum(CONSULTATION_STATUSES),
});
type Values = z.infer<typeof schema>;
const FIELDS = [
  'consulted_at',
  'provider_name',
  'specialty_code',
  'reason',
  'notes',
  'outcome_summary',
  'status',
] as const;

function ConsultationForm({
  consultation,
  onClose,
}: {
  consultation: ConsultationOut | null;
  onClose: () => void;
}) {
  const { t } = useTranslation('care');
  const toast = useToast();
  const specialties = useSpecialties({ staleTime: 60 * 60 * 1000 });
  const create = useCreateConsultation();
  const update = useUpdateConsultation();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      consulted_at: toDateTimeInput(consultation?.consulted_at ?? new Date()),
      provider_name: consultation?.provider_name ?? '',
      specialty_code: consultation?.specialty_code ?? '',
      reason: consultation?.reason ?? '',
      notes: consultation?.notes ?? '',
      outcome_summary: consultation?.outcome_summary ?? '',
      status: consultation?.status ?? 'done',
    },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const input = {
      consulted_at: values.consulted_at,
      provider_name: orNull(values.provider_name),
      specialty_code: orNull(values.specialty_code),
      reason: orNull(values.reason),
      notes: orNull(values.notes),
      outcome_summary: orNull(values.outcome_summary),
      status: values.status,
    };
    const handlers = {
      onSuccess: () => {
        toast.success(t(consultation ? 'consultations.updated' : 'consultations.created'));
        onClose();
      },
      onError: (error: Error) => {
        if (!applyApiFieldErrors(error, setError, FIELDS)) setFormError(error.message);
      },
    };
    if (consultation) update.mutate({ id: consultation.id, input }, handlers);
    else create.mutate(input, handlers);
  });

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t(consultation ? 'consultations.editTitle' : 'consultations.createTitle')}
      description={t('consultations.formIntro')}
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
          label={t('fields.consulted_at')}
          required
          error={fe(errors.consulted_at?.message)}
        >
          <Input type="datetime-local" {...register('consulted_at')} />
        </FormField>
        <FormField label={t('fields.status')} required>
          <Select
            {...register('status')}
            options={CONSULTATION_STATUSES.map((s) => ({
              value: s,
              label: t(`common:enum.ConsultationStatus.${s}`),
            }))}
          />
        </FormField>
        <FormField
          label={t('fields.provider_name')}
          optional
          hint={t('consultations.providerHint')}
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
        <FormField label={t('fields.reason')} optional className="sm:col-span-2">
          <Textarea rows={2} {...register('reason')} />
        </FormField>
        <FormField
          label={t('fields.outcome_summary')}
          optional
          hint={t('consultations.outcomeHint')}
          className="sm:col-span-2"
        >
          <Textarea rows={3} {...register('outcome_summary')} />
        </FormField>
        <FormField label={t('fields.notes')} optional className="sm:col-span-2">
          <Textarea rows={2} {...register('notes')} />
        </FormField>
      </div>
    </Modal>
  );
}

function Detail({ label, value }: { label: string; value: string | null }) {
  if (!value) return null;
  return (
    <div>
      <dt className="text-sm font-medium text-ink-600">{label}</dt>
      <dd className="whitespace-pre-line text-ink-900">{value}</dd>
    </div>
  );
}

/** Consultations: patient records are editable; clinician records only accept a status change. */
export function ConsultationsTab() {
  const { t } = useTranslation('care');
  const toast = useToast();
  const consultations = useConsultations();
  const update = useUpdateConsultation();
  const remove = useDeleteConsultation();
  const specialtyName = useSpecialtyName();
  const [editing, setEditing] = useState<ConsultationOut | 'new' | null>(null);
  const [deleting, setDeleting] = useState<ConsultationOut | null>(null);

  const sorted = useMemo(
    () =>
      [...(consultations.data ?? [])].sort((a, b) => b.consulted_at.localeCompare(a.consulted_at)),
    [consultations.data],
  );

  const changeStatus = (item: ConsultationOut, status: ConsultationOut['status']) =>
    update.mutate(
      { id: item.id, input: { status } },
      {
        onSuccess: () => toast.success(t('statusUpdated')),
        onError: (error) => toast.error(t('errors.statusFailed'), error.message),
      },
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-ink-600">{t('consultations.intro')}</p>
        <Button leftIcon={Plus} onClick={() => setEditing('new')}>
          {t('consultations.add')}
        </Button>
      </div>
      {consultations.isPending ? (
        <LoadingState />
      ) : consultations.isError ? (
        <ErrorState
          error={consultations.error}
          onRetry={() => void consultations.refetch()}
          retrying={consultations.isFetching}
        />
      ) : sorted.length === 0 ? (
        <EmptyState
          icon={Stethoscope}
          title={t('consultations.empty')}
          description={t('consultations.emptyHint')}
        />
      ) : (
        <ul className="flex flex-col gap-3" aria-label={t('consultations.listLabel')}>
          {sorted.map((item) => {
            const fromClinician = item.source === 'clinician';
            const who =
              item.provider_name ?? (item.doctor_name ? doctorName(item.doctor_name) : null);
            return (
              <li
                key={item.id}
                className="rounded-xl border border-ink-200 bg-white p-4 shadow-card sm:p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm text-ink-600">
                      <DateText value={item.consulted_at} format="datetime" />
                    </p>
                    <h4 className="text-lg font-semibold text-ink-900">
                      {who ?? t('consultations.unknownProvider')}
                    </h4>
                    <p className="text-sm text-ink-600">
                      {[specialtyName(item.specialty_code), item.center_name]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <OriginBadge
                      origin={fromClinician ? 'clinician' : 'patient'}
                      mine={!fromClinician}
                    />
                    {item.is_simulated ? <SyntheticDataBadge /> : null}
                    <Badge tone={item.status === 'cancelled' ? 'neutral' : 'brand'}>
                      {t(`common:enum.ConsultationStatus.${item.status}`)}
                    </Badge>
                  </div>
                </div>
                <dl className="mt-3 grid gap-3 sm:grid-cols-2">
                  <Detail label={t('fields.reason')} value={item.reason} />
                  <Detail label={t('fields.outcome_summary')} value={item.outcome_summary} />
                  <Detail label={t('fields.notes')} value={item.notes} />
                </dl>
                {item.document_ids.length > 0 ? (
                  <p className="mt-2 text-sm text-ink-600">
                    {t('consultations.documents', { count: item.document_ids.length })}
                  </p>
                ) : null}
                {fromClinician ? (
                  <p className="mt-3 text-sm text-ink-600">
                    {t('consultations.clinicianReadonly')}
                  </p>
                ) : null}
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-ink-100 pt-3">
                  <StatusSelect
                    enumName="ConsultationStatus"
                    values={CONSULTATION_STATUSES}
                    value={item.status}
                    disabled={update.isPending}
                    onChange={(status) => changeStatus(item, status)}
                  />
                  {fromClinician ? null : (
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
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {editing ? (
        <ConsultationForm
          consultation={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      ) : null}
      <ConfirmDialog
        open={deleting !== null}
        title={t('consultations.deleteTitle')}
        description={t('consultations.deleteDescription')}
        confirmLabel={t('common:actions.delete')}
        loading={remove.isPending}
        onCancel={() => setDeleting(null)}
        onConfirm={() => {
          if (!deleting) return;
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success(t('consultations.deleted'));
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
